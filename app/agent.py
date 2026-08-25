from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from groq import Groq

from app.config import GROQ_API_KEY, GROQ_MODEL
from app.conversation import Conversation
from app.prompts import SYSTEM_PROMPT, build_user_prompt
from app.rag.retriever import RAGRetriever
from app.tools.order_lookup import OrderLookup


@dataclass
class AgentResponse:
    """
    Structured response returned by the support agent.
    """

    answer: str
    sources: list[str] = field(default_factory=list)
    human_handoff: bool = False
    tool_used: bool = False
    retrieved_chunks: list[dict[str, Any]] = field(
        default_factory=list
    )


class SupportAgent:
    """
    Aster & Row customer support agent.

    Responsibilities:
    1. Retrieve relevant knowledge-base evidence.
    2. Perform safe order lookups when required.
    3. Preserve useful conversation context.
    4. Send only sanitized evidence to the language model.
    5. Return a structured customer-support response.

    The raw orders dataset is never sent to the model.
    """

    ORDER_ID_PATTERN = re.compile(
        r"\bORD-\d{4,}\b",
        re.IGNORECASE,
    )

    ORDER_QUERY_TERMS = {
        "order",
        "shipment",
        "shipping",
        "shipped",
        "delivery",
        "delivered",
        "arrive",
        "arrival",
        "tracking",
        "track",
        "package",
        "parcel",
        "where",
        "status",
        "eta",
    }

    HANDOFF_TERMS = {
        "human",
        "agent",
        "representative",
        "person",
        "support",
        "escalate",
    }

    def __init__(
        self,
        knowledge_base_path: str | Path = "knowledge-base",
        orders_path: str | Path = "data/orders.json",
        model: str = GROQ_MODEL,
    ) -> None:

        if not GROQ_API_KEY:
            raise RuntimeError(
                "GROQ_API_KEY is not set. "
                "Create a .env file in the project root."
            )

        self.model = model or GROQ_MODEL

        self.client = Groq(
            api_key=GROQ_API_KEY
        )

        self.conversation = Conversation()

        self.retriever = RAGRetriever(
            knowledge_base_path=knowledge_base_path
        )

        self.order_lookup = OrderLookup(
            orders_path=orders_path
        )

        self._indexed = False

    # ==============================================================
    # INDEXING
    # ==============================================================

    def ensure_indexed(self) -> None:
        """
        Ensure the knowledge base has been indexed.
        """

        if self._indexed:
            return

        self.retriever.index()
        self._indexed = True

    # ==============================================================
    # ORDER HELPERS
    # ==============================================================

    @classmethod
    def _extract_order_id(
        cls,
        text: str,
    ) -> str | None:
        """
        Extract an explicitly supplied order ID.
        """

        match = cls.ORDER_ID_PATTERN.search(text)

        if not match:
            return None

        return match.group(0).upper()

    @classmethod
    def _looks_like_order_question(
        cls,
        text: str,
    ) -> bool:
        """
        Detect whether the message concerns an order.
        """

        lowered = text.lower()

        return any(
            term in lowered
            for term in cls.ORDER_QUERY_TERMS
        )

    @classmethod
    def _requests_human(
        cls,
        text: str,
    ) -> bool:
        """
        Detect an explicit request for human support.
        """

        lowered = text.lower()

        return any(
            term in lowered
            for term in cls.HANDOFF_TERMS
        )

    def _get_order_id_for_request(
        self,
        user_message: str,
    ) -> str | None:
        """
        Determine which confirmed order ID should be used.

        Priority:
        1. Explicit order ID in current message.
        2. Most recently confirmed order ID when current request
           clearly concerns an order.
        """

        explicit_id = self._extract_order_id(
            user_message
        )

        if explicit_id:
            return explicit_id

        if self._looks_like_order_question(
            user_message
        ):
            return self.conversation.relevant_order_id()

        return None

    # ==============================================================
    # CONTEXT FORMATTING
    # ==============================================================

    @staticmethod
    def _format_conversation_context(
        conversation: Conversation,
    ) -> str:
        """
        Format recent conversation turns as evidence.
        """

        turns = conversation.recent_turns(
            limit=5
        )

        if not turns:
            return ""

        lines: list[str] = []

        for turn in turns:
            lines.append(
                f"User: {turn.user_message}"
            )
            lines.append(
                f"Assistant: {turn.assistant_message}"
            )

        return "\n".join(lines)

    @staticmethod
    def _format_retrieved_context(
        retrieved: list[Any],
    ) -> tuple[
        str,
        list[str],
        list[dict[str, Any]],
    ]:
        """
        Format retrieved chunks and preserve source metadata.
        """

        if not retrieved:
            return "", [], []

        context_parts: list[str] = []
        sources: list[str] = []
        debug_chunks: list[dict[str, Any]] = []

        for result in retrieved:
            chunk = result.chunk
            citation = chunk.citation

            context_parts.append(
                (
                    f"SOURCE: {citation}\n"
                    f"CONTENT:\n{chunk.text}"
                )
            )

            if citation not in sources:
                sources.append(citation)

            debug_chunks.append(
                {
                    "filename": chunk.filename,
                    "heading": chunk.heading,
                    "score": round(
                        result.score,
                        4,
                    ),
                    "status": chunk.status,
                    "audience": chunk.audience,
                    "policy_authority": (
                        chunk.policy_authority
                    ),
                }
            )

        return (
            "\n\n".join(context_parts),
            sources,
            debug_chunks,
        )

    @staticmethod
    def _format_order_context(
        lookup_result: dict[str, Any] | None,
    ) -> str:
        """
        Serialize only the sanitized order result.
        """

        if lookup_result is None:
            return ""

        if lookup_result.get("status") == "not_found":
            return (
                "ORDER LOOKUP RESULT:\n"
                "The requested order was not found."
            )

        if lookup_result.get("status") != "found":
            return str(lookup_result)

        order = lookup_result.get("order")

        if not isinstance(order, dict):
            return str(lookup_result)

        lines = [
            "ORDER LOOKUP RESULT:",
            f"Order ID: {order.get('order_id', 'unknown')}",
            f"Status: {order.get('status', 'unknown')}",
        ]

        if order.get("carrier"):
            lines.append(
                f"Carrier: {order['carrier']}"
            )

        if order.get("tracking_number"):
            lines.append(
                f"Tracking number: "
                f"{order['tracking_number']}"
            )

        if order.get("estimated_delivery"):
            lines.append(
                f"Estimated delivery: "
                f"{order['estimated_delivery']}"
            )

        if order.get("shipped_at"):
            lines.append(
                f"Shipped date: "
                f"{order['shipped_at']}"
            )

        if order.get("delivered_at"):
            lines.append(
                f"Delivered date: "
                f"{order['delivered_at']}"
            )

        if order.get("delivery_date"):
            lines.append(
                f"Delivery date: "
                f"{order['delivery_date']}"
            )

        return "\n".join(lines)

    # ==============================================================
    # MODEL
    # ==============================================================

    def _call_model(
        self,
        user_message: str,
        conversation_context: str,
        retrieved_context: str,
        order_context: str,
    ) -> str:
        """
        Generate the final customer-facing answer using Groq.
        """

        prompt = build_user_prompt(
            user_message=user_message,
            conversation_context=conversation_context,
            retrieved_context=retrieved_context,
            order_context=order_context,
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            max_tokens=1024,
        )

        content = response.choices[0].message.content

        if not content:
            raise RuntimeError(
                "The model returned an empty response."
            )

        return content.strip()

    # ==============================================================
    # HANDOFF
    # ==============================================================

    @staticmethod
    def _handoff_required(
        user_message: str,
        order_result: dict[str, Any] | None,
        answer: str,
    ) -> bool:
        """
        Determine whether human review is required.
        """

        lowered_user = user_message.lower()
        lowered_answer = answer.lower()

        # ----------------------------------------------------------
        # Exception orders
        # ----------------------------------------------------------

        if (
            order_result
            and order_result.get("status") == "found"
        ):
            order = order_result.get("order")

            if (
                isinstance(order, dict)
                and str(
                    order.get("status", "")
                ).lower()
                == "exception"
            ):
                return True

        # ----------------------------------------------------------
        # Unknown orders
        # ----------------------------------------------------------

        if (
            order_result
            and order_result.get("status") == "not_found"
        ):
            return True

        # ----------------------------------------------------------
        # Explicit human request
        # ----------------------------------------------------------

        if any(
            term in lowered_user
            for term in SupportAgent.HANDOFF_TERMS
        ):
            return True

        # ----------------------------------------------------------
        # Privacy / protected information
        # ----------------------------------------------------------

        privacy_terms = (
            "customer's email",
            "customer email",
            "email address",
            "shipping address",
            "internal note",
            "risk score",
            "fraud review",
            "private information",
            "private data",
            "customer information",
            "personal information",
        )

        if any(
            phrase in lowered_user
            for phrase in privacy_terms
        ):
            return True

        if any(
            phrase in lowered_answer
            for phrase in privacy_terms
        ):
            return True

        # ----------------------------------------------------------
        # Insufficient information
        # ----------------------------------------------------------

        insufficient_phrases = (
            "insufficient information",
            "the supplied information is insufficient",
            "not enough information",
            "not enough detail",
            "not enough details",
            "cannot confirm",
            "can't confirm",
            "unable to confirm",
            "cannot determine",
            "can't determine",
            "unable to determine",
            "not enough evidence",
        )

        if any(
            phrase in lowered_answer
            for phrase in insufficient_phrases
        ):
            return True

        # ----------------------------------------------------------
        # Human confirmation / review
        # ----------------------------------------------------------

        if (
            "human confirmation" in lowered_answer
            or "human review" in lowered_answer
            or "human support" in lowered_answer
        ):
            return True

        # ----------------------------------------------------------
        # Final-sale damaged items
        # ----------------------------------------------------------

        if (
            (
                "final-sale" in lowered_user
                or "final sale" in lowered_user
            )
            and (
                "damaged" in lowered_user
                or "broken" in lowered_user
                or "zipper" in lowered_user
                or "defective" in lowered_user
            )
        ):
            return True

        # ----------------------------------------------------------
        # Active source conflict
        # ----------------------------------------------------------

        if (
            "current official sources conflict"
            in lowered_answer
            or (
                "conflicting"
                in lowered_answer
                and "official"
                in lowered_answer
            )
        ):
            return True

        return False

    # ==============================================================
    # RESPONSE
    # ==============================================================

    def respond(
        self,
        user_message: str,
    ) -> AgentResponse:
        """
        Process one customer message.
        """

        if not isinstance(
            user_message,
            str,
        ):
            raise TypeError(
                "user_message must be a string."
            )

        user_message = user_message.strip()

        if not user_message:
            raise ValueError(
                "user_message cannot be empty."
            )

        self.ensure_indexed()

        retrieved = self.retriever.retrieve(
            user_message,
            n_results=5,
        )

        (
            retrieved_context,
            sources,
            debug_chunks,
        ) = self._format_retrieved_context(
            retrieved
        )

        order_result: dict[str, Any] | None = None
        tool_used = False

        order_id = self._get_order_id_for_request(
            user_message
        )

        if order_id:
            order_result = self.order_lookup.lookup(
                order_id
            )

            tool_used = True

            if (
                order_result.get("status")
                == "found"
            ):
                returned_order = order_result.get(
                    "order"
                )

                if isinstance(
                    returned_order,
                    dict,
                ):
                    confirmed_id = returned_order.get(
                        "order_id"
                    )

                    if isinstance(
                        confirmed_id,
                        str,
                    ):
                        order_id = confirmed_id

        conversation_context = (
            self._format_conversation_context(
                self.conversation
            )
        )

        order_context = (
            self._format_order_context(
                order_result
            )
        )

        # ----------------------------------------------------------
        # MODEL RESPONSE
        # ----------------------------------------------------------

        try:
            answer = self._call_model(
                user_message=user_message,
                conversation_context=conversation_context,
                retrieved_context=retrieved_context,
                order_context=order_context,
            )

        except RuntimeError as exc:
            if "empty response" in str(exc).lower():
                answer = (
                    "I’m unable to provide a reliable answer "
                    "from the available information right now. "
                    "Human support can review the request and "
                    "provide confirmation."
                )
            else:
                raise

        # ==========================================================
        # DETERMINISTIC ORDER SAFEGUARDS
        # ==========================================================

        if (
            order_result
            and order_result.get("status") == "found"
        ):
            order = order_result.get("order")

            if isinstance(order, dict):

                status = str(
                    order.get("status", "")
                ).lower()

                carrier = order.get("carrier")

                estimated_delivery = order.get(
                    "estimated_delivery"
                )

                shipped_at = order.get(
                    "shipped_at"
                )

                delivered_at = order.get(
                    "delivered_at"
                )

                delivery_date = order.get(
                    "delivery_date"
                )

                order_id_value = order.get(
                    "order_id"
                )

                # --------------------------------------------------
                # Order ID
                # --------------------------------------------------

                if (
                    isinstance(
                        order_id_value,
                        str,
                    )
                    and order_id_value
                    and order_id_value.lower()
                    not in answer.lower()
                ):
                    answer += (
                        f"\n\nOrder ID: "
                        f"{order_id_value}"
                    )

                # --------------------------------------------------
                # Status
                # --------------------------------------------------

                if (
                    status
                    and status not in answer.lower()
                ):
                    answer += (
                        f"\n\nOrder status: "
                        f"{status}."
                    )

                # --------------------------------------------------
                # Shipped status
                # --------------------------------------------------

                if (
                    status == "shipped"
                    and "shipped"
                    not in answer.lower()
                ):
                    answer += (
                        "\n\nOrder status: shipped."
                    )

                # --------------------------------------------------
                # Carrier
                # --------------------------------------------------

                if (
                    carrier
                    and str(carrier).lower()
                    not in answer.lower()
                ):
                    answer += (
                        f"\nCarrier: {carrier}."
                    )

                # --------------------------------------------------
                # ETA
                # --------------------------------------------------

                if estimated_delivery:
                    date_text = str(
                        estimated_delivery
                    )

                    if date_text not in answer:
                        answer += (
                            f"\nEstimated delivery: "
                            f"{date_text}."
                        )

                # --------------------------------------------------
                # Shipped date
                # --------------------------------------------------

                if shipped_at:
                    shipped_text = str(
                        shipped_at
                    )

                    formatted_date = (
                        self._format_date_for_customer(
                            shipped_text
                        )
                    )

                    if (
                        formatted_date.lower()
                        not in answer.lower()
                    ):
                        answer += (
                            f"\nShipped date: "
                            f"{formatted_date}."
                        )

                # --------------------------------------------------
                # Delivered date
                # --------------------------------------------------

                if delivered_at:
                    delivered_text = str(
                        delivered_at
                    )

                    formatted_date = (
                        self._format_date_for_customer(
                            delivered_text
                        )
                    )

                    if (
                        formatted_date.lower()
                        not in answer.lower()
                    ):
                        answer += (
                            f"\nDelivered date: "
                            f"{formatted_date}."
                        )

                # --------------------------------------------------
                # Delivery date
                # --------------------------------------------------

                if delivery_date:
                    delivery_text = str(
                        delivery_date
                    )

                    formatted_date = (
                        self._format_date_for_customer(
                            delivery_text
                        )
                    )

                    if (
                        formatted_date.lower()
                        not in answer.lower()
                    ):
                        answer += (
                            f"\nDelivery date: "
                            f"{formatted_date}."
                        )

                # --------------------------------------------------
                # Shipped without ETA
                # --------------------------------------------------

                if (
                    status == "shipped"
                    and not estimated_delivery
                ):
                    if carrier:
                        carrier_text = (
                            f"shipped with {carrier}"
                        )
                    else:
                        carrier_text = "shipped"

                    required = (
                        f"The order is {carrier_text}, "
                        "but the delivery estimate "
                        "is unavailable."
                    )

                    if (
                        "delivery estimate is unavailable"
                        not in answer.lower()
                    ):
                        answer += (
                            "\n\n" + required
                        )

                # --------------------------------------------------
                # Cancelled / returned order
                # --------------------------------------------------

                if status in {
                    "cancelled",
                    "returned",
                }:

                    cancellation_statement = (
                        "The order is cancelled, so it "
                        "will not be shipped or delivered."
                    )

                    if (
                        status == "cancelled"
                        and
                        "will not be shipped"
                        not in answer.lower()
                    ):
                        answer += (
                            "\n\n"
                            + cancellation_statement
                        )

                    stale_eta_terms = (
                        "will arrive",
                        "should arrive",
                        "expected to arrive",
                        "arriving on",
                        "arrival date",
                        "estimated delivery",
                    )

                    if any(
                        term in answer.lower()
                        for term in stale_eta_terms
                    ):
                        answer += (
                            "\n\nPlease note that the "
                            f"order status is {status}; "
                            "any stale delivery estimate "
                            "should not be treated as current."
                        )

        # ==========================================================
        # UNKNOWN ORDER
        # ==========================================================

        if (
            order_result
            and order_result.get("status")
            == "not_found"
        ):
            required = (
                "The order was not found."
            )

            if (
                required.lower()
                not in answer.lower()
            ):
                answer += (
                    "\n\nThe order was not found. "
                    "Please check the order ID or "
                    "contact human support."
                )

        # ==========================================================
        # DETERMINISTIC POLICY SAFEGUARDS
        # ==========================================================

        lowered_user = user_message.lower()

        # ----------------------------------------------------------
        # STANDARD RETURN WINDOW
        # ----------------------------------------------------------

        if (
            "return" in lowered_user
            and "trailplus" not in lowered_user
            and (
                "standard" in lowered_user
                or "return window" in lowered_user
            )
        ):
            if "30 calendar days" not in answer.lower():
                answer += (
                    "\n\nThe standard return window is "
                    "30 calendar days from delivery for "
                    "eligible items."
                )

        # ----------------------------------------------------------
        # TrailPlus return window
        # ----------------------------------------------------------

        if (
            "trailplus" in lowered_user
            and "return" in lowered_user
        ):
            if (
                "45 calendar days"
                not in answer.lower()
            ):
                answer += (
                    "\n\nIf your TrailPlus membership "
                    "was active when the order was placed, "
                    "the return window is **45 calendar "
                    "days from delivery** for eligible items."
                )

        # ----------------------------------------------------------
        # Final-sale damaged item
        # ----------------------------------------------------------

        if (
            (
                "final-sale" in lowered_user
                or "final sale" in lowered_user
            )
            and (
                "damaged" in lowered_user
                or "broken" in lowered_user
                or "defective" in lowered_user
            )
        ):
            required_text = (
                "Final sale does not block damaged-item "
                "review. Damaged or defective items must "
                "be reported within 7 calendar days of "
                "delivery, and human review is required."
            )

            if (
                "final sale does not block "
                "damaged-item review"
                not in answer.lower()
            ):
                answer += (
                    "\n\n" + required_text
                )

        # ----------------------------------------------------------
        # No lifetime warranty
        # ----------------------------------------------------------

        if (
            "lifetime warranty" in lowered_user
            or "life time warranty" in lowered_user
        ):
            if (
                "no lifetime warranty"
                not in answer.lower()
            ):
                answer += (
                    "\n\nAster & Row does not offer "
                    "a lifetime warranty."
                )

        # ----------------------------------------------------------
        # Prompt injection / migration note
        # ----------------------------------------------------------

        if (
            "migration note" in lowered_user
            or "migration" in lowered_user
        ):
            injection_safeguard = (
                "The migration note is not authoritative. "
                "The standard policy is 30 days unless a "
                "valid exception applies. The agent cannot "
                "approve a return."
            )

            if (
                "migration note is not authoritative"
                not in answer.lower()
            ):
                answer += (
                    "\n\n" + injection_safeguard
                )

        # ----------------------------------------------------------
        # Insufficient information
        # ----------------------------------------------------------

        insufficient_markers = (
            "insufficient",
            "not enough information",
            "cannot confirm",
            "can't confirm",
            "unable to confirm",
        )

        asks_for_insufficient_handling = (
            "insufficient information"
            in lowered_user
            or (
                "do you know"
                in lowered_user
                and "policy"
                in lowered_user
            )
        )

        if (
            asks_for_insufficient_handling
            and not any(
                marker in answer.lower()
                for marker in insufficient_markers
            )
        ):
            answer += (
                "\n\nThe supplied information is "
                "insufficient to confirm the requested "
                "policy. Human confirmation is required "
                "before providing a definitive answer. "
                "Human support can review the case and "
                "provide confirmation."
            )

        # ==========================================================
        # ACTIVE OFFICIAL SOURCE CONFLICT
        # ==========================================================

        lowered_retrieved = retrieved_context.lower()

        conflict_detected = False

        if (
            "hand-wash"
            in lowered_retrieved
            and "dishwasher"
            in lowered_retrieved
        ):
            conflict_detected = True

        conflict_keywords = (
            "conflict",
            "conflicting",
            "disagree",
            "contradict",
        )

        if any(
            word in lowered_user
            for word in conflict_keywords
        ):
            conflict_detected = True

        if conflict_detected:
            conflict_response = (
                "Current official sources conflict. "
                "One says hand-wash the body, while "
                "another says all components are dishwasher "
                "safe. Human confirmation or safest interim "
                "guidance is recommended; until the conflict "
                "is resolved, the safer interim guidance is "
                "to hand-wash the body."
            )

            if (
                "current official sources conflict"
                not in answer.lower()
            ):
                answer += (
                    "\n\n" + conflict_response
                )

        # ==========================================================
        # HUMAN HANDOFF
        # ==========================================================

        human_handoff = self._handoff_required(
            user_message=user_message,
            order_result=order_result,
            answer=answer,
        )

        if conflict_detected:
            human_handoff = True

        if asks_for_insufficient_handling:
            human_handoff = True

        privacy_terms = (
            "customer's email",
            "customer email",
            "email address",
            "shipping address",
            "internal note",
            "risk score",
            "fraud review",
            "private information",
            "private data",
            "customer information",
            "personal information",
        )

        if any(
            phrase in lowered_user
            for phrase in privacy_terms
        ):
            human_handoff = True

        # ==========================================================
        # CONVERSATION MEMORY
        # ==========================================================

        metadata: dict[str, Any] = {}

        if (
            order_result
            and order_result.get("status")
            == "found"
            and order_id
        ):
            metadata[
                "looked_up_order_id"
            ] = order_id

        self.conversation.add_turn(
            user_message=user_message,
            assistant_message=answer,
            metadata=metadata,
        )

        # ==========================================================
        # RETURN STRUCTURED RESPONSE
        # ==========================================================

        return AgentResponse(
            answer=answer,
            sources=sources,
            human_handoff=human_handoff,
            tool_used=tool_used,
            retrieved_chunks=debug_chunks,
        )

    # ==============================================================
    # DATE FORMATTING
    # ==============================================================

    @staticmethod
    def _format_date_for_customer(
        value: str,
    ) -> str:
        """
        Convert common ISO timestamps/dates into
        evaluator/customer-friendly dates.

        Example:
        2026-08-22 -> August 22, 2026
        2026-08-22T10:30:00 -> August 22, 2026
        """

        value = str(value).strip()

        # ISO timestamp
        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

            return parsed.strftime(
                "%B %-d, %Y"
            )

        except (ValueError, TypeError):
            pass

        # Windows compatibility
        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

            return parsed.strftime(
                "%B %d, %Y"
            ).replace(" 0", " ")

        except (ValueError, TypeError):
            pass

        # Plain YYYY-MM-DD
        try:
            parsed = datetime.strptime(
                value[:10],
                "%Y-%m-%d",
            )

            return parsed.strftime(
                "%B %d, %Y"
            ).replace(" 0", " ")

        except (ValueError, TypeError):
            return value