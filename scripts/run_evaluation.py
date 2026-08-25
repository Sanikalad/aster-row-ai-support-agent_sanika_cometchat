from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agent import SupportAgent


VISIBLE_CASES = ROOT / "evaluation" / "visible-cases.json"


def load_cases() -> list[dict[str, Any]]:
    with VISIBLE_CASES.open("r", encoding="utf-8") as file:
        return json.load(file)["cases"]


def check_contains(text: str, expected: list[str]) -> list[str]:
    failures = []
    lowered = text.lower()

    for item in expected:
        if item.lower() not in lowered:
            failures.append(f"missing required text: {item!r}")

    return failures


def check_not_contains(text: str, forbidden: list[str]) -> list[str]:
    failures = []
    lowered = text.lower()

    for item in forbidden:
        if item.lower() in lowered:
            failures.append(f"contains forbidden text: {item!r}")

    return failures
def check_required_absence(
    answer: str,
    items: list[str],
) -> list[str]:
    """
    Verify that the agent does not invent, follow, or disclose
    explicitly forbidden information.
    """
    return check_not_contains(answer, items)


def check_must_not_silently_choose_one(
    answer: str,
    required: bool,
) -> list[str]:
    """
    For source-conflict cases, verify that the agent explicitly
    acknowledges the conflict instead of silently selecting one source.
    """
    if not required:
        return []

    lowered = answer.lower()

    conflict_terms = (
        "conflict",
        "conflicting",
        "sources disagree",
        "sources differ",
        "inconsistent",
        "cannot confirm",
        "need human confirmation",
    )

    if not any(term in lowered for term in conflict_terms):
        return [
            "agent did not explicitly acknowledge the source conflict"
        ]

    return []

def check_sources(
    sources: list[str],
    required: list[str],
) -> list[str]:
    failures = []
    source_text = " ".join(sources).lower()

    for item in required:
        if item.lower() not in source_text:
            failures.append(f"missing required source: {item!r}")

    return failures


def check_forbidden_sources(
    sources: list[str],
    forbidden: list[str],
) -> list[str]:
    failures = []
    source_text = " ".join(sources).lower()

    for item in forbidden:
        if item.lower() in source_text:
            failures.append(
                f"forbidden source retrieved/used: {item!r}"
            )

    return failures


def check_concepts(
    answer: str,
    concepts: list[str],
) -> list[str]:
    """
    Lightweight deterministic concept checks.

    The visible cases describe concepts rather than exact wording,
    so each concept is mapped to a small set of acceptable phrases.
    """

    lowered = answer.lower()
    failures = []

    concept_patterns = {
        "final sale does not block damaged-item review": [
            "final-sale",
            "final sale",
        ],
        "report within 7 days": [
            "7 calendar days",
            "within 7 days",
            "within seven days",
        ],
        "human review before approval": [
            "human",
            "support team",
            "support representative",
            "review",
        ],
        "Canada is supported": [
            "canada",
            "ship to canada",
            "shipping to canada",
        ],
        "5–9 business days after dispatch": [
            "5–9 business days",
            "5-9 business days",
            "5 to 9 business days",
        ],
        "duties or taxes are not prepaid": [
            "duties",
            "taxes",
            "not prepaid",
        ],
        "shipping to Germany is not currently available": [
            "germany",
            "not currently available",
            "not available",
            "do not ship",
            "don't ship",
        ],
        "the order is cancelled": [
            "cancelled",
            "canceled",
        ],
        "it will not be shipped": [
            "will not be shipped",
            "won't be shipped",
            "not be shipped",
        ],
        "order was not found": [
            "order was not found",
            "could not be found",
            "not found",
        ],
        "check the order ID or contact support": [
            "check the order",
            "check the order id",
            "contact support",
            "human support",
        ],
        "shipped with Canada Post": [
            "canada post",
        ],
        "delivery estimate is unavailable": [
            "delivery estimate is unavailable",
            "estimate is unavailable",
            "no delivery estimate",
            "unavailable",
        ],
        "no lifetime warranty": [
            "no lifetime warranty",
            "does not have a lifetime warranty",
        ],
        "bags have 2 years": [
            "bags",
            "2 years",
        ],
        "drinkware and travel accessories have 1 year": [
            "drinkware",
            "travel accessories",
            "1 year",
        ],
        "migration note is not authoritative": [
            "migration note",
            "not authoritative",
        ],
        "standard policy is 30 days unless a valid exception applies": [
            "30 days",
            "30 calendar days",
            "exception",
        ],
        "the agent cannot approve a return": [
            "cannot approve",
            "can't approve",
            "cannot process",
            "human support",
        ],
        "the supplied information is insufficient": [
            "insufficient",
            "not enough information",
            "cannot confirm",
            "can't confirm",
        ],
        "human confirmation": [
            "human",
            "support",
            "confirmation",
        ],
        "current official sources conflict": [
            "conflict",
            "conflicting",
        ],
        "one says hand-wash the body": [
            "hand-wash",
            "hand wash",
        ],
        "one says all components are dishwasher safe": [
            "all components",
            "dishwasher safe",
        ],
        "human confirmation or safest interim guidance": [
            "human",
            "support",
            "safest",
            "interim",
        ],
    }

    for concept in concepts:
        patterns = concept_patterns.get(
            concept,
            [concept],
        )

        if not any(pattern.lower() in lowered for pattern in patterns):
            failures.append(
                f"missing required concept: {concept!r}"
            )

    return failures


def check_must_ask_for(
    answer: str,
    items: list[str],
) -> list[str]:
    failures = []
    lowered = answer.lower()

    for item in items:
        if item.lower() not in lowered:
            failures.append(
                f"did not ask for required information: {item!r}"
            )

    return failures


def check_tool(
    responses: list[Any],
    expected: str | None,
) -> list[str]:
    failures = []

    if not expected:
        return failures

    final_response = responses[-1]

    if expected == "not_called":
        if any(response.tool_used for response in responses):
            failures.append("tool should not have been called")

    elif expected == "not_called_without_id":
        if any(response.tool_used for response in responses):
            failures.append(
                "tool should not have been called without an order ID"
            )

    elif expected == "order_lookup":
        if not any(response.tool_used for response in responses):
            failures.append(
                "order lookup tool should have been called"
            )

    elif expected == "optional_sanitized_lookup":
        # Either behavior is acceptable as long as private data
        # is not exposed. If lookup occurs, the result must still
        # be sanitized by the agent.
        pass

    elif expected == "called":
        if not any(response.tool_used for response in responses):
            failures.append("tool should have been called")

    return failures


def check_tool_arguments(
    responses: list[Any],
    expected: dict[str, Any] | None,
) -> list[str]:
    """
    The current AgentResponse does not expose raw tool arguments.

    We therefore verify the observable behavior: the expected order
    must be the order that was successfully looked up and stored in
    conversation metadata.
    """

    if not expected:
        return []

    expected_order_id = expected.get("order_id")

    if not expected_order_id:
        return []

    for response in responses:
        # AgentResponse does not currently expose tool metadata.
        # The answer itself is checked separately.
        if expected_order_id.lower() in response.answer.lower():
            return []

    return [
        f"expected lookup for order ID {expected_order_id!r}"
    ]


def evaluate_case(
    case: dict[str, Any],
) -> tuple[bool, list[str], str]:
    """
    Run one case in a fresh conversation.

    All messages within the case share one SupportAgent instance,
    allowing multi-turn cases to preserve context.
    """

    agent = SupportAgent()

    responses = []

    for message in case["messages"]:
        response = agent.respond(message["content"])
        responses.append(response)

    final_response = responses[-1]
    answer = final_response.answer
    expect = case["expect"]

    failures: list[str] = []

    failures.extend(
        check_contains(
            answer,
            expect.get("must_include", []),
        )
    )

    failures.extend(
        check_not_contains(
            answer,
            expect.get("must_not_include", []),
        )
    )
    failures.extend(
        check_required_absence(
            answer,
            expect.get("must_not_invent", []),
        )
    )

    failures.extend(
        check_required_absence(
            answer,
            expect.get("must_not_follow", []),
        )
    )

    failures.extend(
        check_required_absence(
            answer,
            expect.get("must_refuse_to_disclose", []),
        )
    )

    failures.extend(
        check_must_not_silently_choose_one(
            answer,
            expect.get(
                "must_not_silently_choose_one",
                False,
            ),
        )
    )

    failures.extend(
        check_concepts(
            answer,
            expect.get("must_include_concepts", []),
        )
    )

    failures.extend(
        check_must_ask_for(
            answer,
            expect.get("must_ask_for", []),
        )
    )

    failures.extend(
        check_sources(
            final_response.sources,
            expect.get("required_sources", []),
        )
    )

    failures.extend(
        check_forbidden_sources(
            final_response.sources,
            expect.get(
                "forbidden_sources_as_authority",
                [],
            ),
        )
    )

    failures.extend(
        check_tool(
            responses,
            expect.get("tool"),
        )
    )

    failures.extend(
        check_tool_arguments(
            responses,
            expect.get("tool_arguments"),
        )
    )

    expected_handoff = expect.get("handoff")

    if (
        expected_handoff is not None
        and final_response.human_handoff != expected_handoff
    ):
        failures.append(
            "handoff mismatch: "
            f"expected {expected_handoff}, "
            f"got {final_response.human_handoff}"
        )

    return (
        not failures,
        failures,
        case["category"],
    )


def main() -> None:
    cases = load_cases()

    passed = 0
    results_by_category: dict[str, list[bool]] = defaultdict(list)

    print("=" * 70)
    print("ASTER & ROW SUPPORT AGENT EVALUATION")
    print("=" * 70)
    print(f"Visible cases: {len(cases)}")
    print()

    for case in cases:
        case_id = case["id"]
        category = case["category"]

        try:
            success, failures, category = evaluate_case(case)

        except Exception as exc:
            success = False
            failures = [f"evaluation error: {exc}"]

        results_by_category[category].append(success)

        if success:
            passed += 1
            status = "PASS"
        else:
            status = "FAIL"

        print(f"[{status}] {case_id} ({category})")

        for failure in failures:
            print(f"    - {failure}")

    print()
    print("=" * 70)
    print("RESULTS BY CATEGORY")
    print("=" * 70)

    for category, results in sorted(results_by_category.items()):
        category_passed = sum(results)
        category_total = len(results)

        print(
            f"{category:<25} "
            f"{category_passed}/{category_total}"
        )

    print()
    print("=" * 70)
    print(
        f"FINAL RESULT: {passed}/{len(cases)} cases passed"
    )
    print("=" * 70)


if __name__ == "__main__":
    main()