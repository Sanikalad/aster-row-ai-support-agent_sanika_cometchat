from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ConversationTurn:
    """
    One user/assistant exchange.

    The metadata field can store application-level information
    such as an order ID that was successfully looked up.
    """

    user_message: str
    assistant_message: str
    metadata: dict[str, Any] = field(default_factory=dict)


class Conversation:
    """
    Small in-memory conversation manager.

    The conversation history is intentionally bounded so that the
    agent does not receive an unbounded amount of old context.

    Application code should still decide which historical context
    is relevant to the current user message.
    """

    def __init__(
        self,
        max_turns: int = 10,
    ) -> None:
        if max_turns < 1:
            raise ValueError(
                "max_turns must be at least 1."
            )

        self.max_turns = max_turns
        self._turns: list[ConversationTurn] = []

    @property
    def turns(self) -> list[ConversationTurn]:
        """
        Return a copy of the stored turns.
        """

        return list(self._turns)

    def add_turn(
        self,
        user_message: str,
        assistant_message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """
        Add one completed conversation turn.

        Only application-generated metadata should be stored here.
        """

        turn = ConversationTurn(
            user_message=user_message,
            assistant_message=assistant_message,
            metadata=metadata or {},
        )

        self._turns.append(turn)

        if len(self._turns) > self.max_turns:
            self._turns = self._turns[
                -self.max_turns:
            ]

    def recent_turns(
        self,
        limit: int | None = None,
    ) -> list[ConversationTurn]:
        """
        Return the most recent turns.
        """

        if limit is None:
            limit = self.max_turns

        if limit < 1:
            return []

        return self._turns[-limit:]

    def relevant_order_id(self) -> str | None:
        """
        Return the most recently confirmed order ID.

        This is deliberately based only on metadata created by
        the application after a successful lookup. It does not
        attempt to extract or trust arbitrary text from conversation
        messages.
        """

        for turn in reversed(self._turns):
            order_id = turn.metadata.get(
                "looked_up_order_id"
            )

            if isinstance(order_id, str) and order_id:
                return order_id

        return None

    def clear(self) -> None:
        """
        Clear the conversation.
        """

        self._turns.clear()