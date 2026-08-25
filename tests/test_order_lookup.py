from pathlib import Path

from app.tools.order_lookup import OrderLookup


ORDERS_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "orders.json"
)


def make_lookup() -> OrderLookup:
    return OrderLookup(ORDERS_PATH)


def test_lookup_finds_existing_order():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1007")

    assert result["status"] == "found"
    assert result["order"]["order_id"] == "ORD-1007"
    assert result["order"]["status"] == "shipped"


def test_lookup_normalizes_case_and_whitespace():
    lookup = make_lookup()

    result = lookup.lookup("  ord-1007  ")

    assert result["status"] == "found"
    assert result["order"]["order_id"] == "ORD-1007"


def test_lookup_requires_order_id():
    lookup = make_lookup()

    result = lookup.lookup(None)

    assert result == {
        "status": "missing_order_id",
        "order": None,
    }


def test_lookup_rejects_empty_order_id():
    lookup = make_lookup()

    result = lookup.lookup("   ")

    assert result == {
        "status": "missing_order_id",
        "order": None,
    }


def test_lookup_returns_not_found_for_unknown_id():
    lookup = make_lookup()

    result = lookup.lookup("ORD-9999")

    assert result == {
        "status": "not_found",
        "order": None,
    }


def test_lookup_never_exposes_customer_information():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1007")

    order = result["order"]

    assert "customer" not in order
    assert "name" not in order
    assert "email" not in order
    assert "shipping_address" not in order


def test_lookup_never_exposes_internal_information():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1007")

    order = result["order"]

    assert "internal" not in order
    assert "risk_score" not in order
    assert "warehouse_note" not in order
    assert "support_tags" not in order


def test_lookup_does_not_expose_internal_item_sku():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1007")

    items = result["order"]["items"]

    assert items
    assert "sku" not in items[0]
    assert items[0]["name"] == "Atlas Weekender"
    assert items[0]["quantity"] == 1
    assert items[0]["final_sale"] is False


def test_cancelled_order_does_not_expose_stale_delivery_information():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1004")

    order = result["order"]

    assert result["status"] == "found"
    assert order["status"] == "cancelled"
    assert order["customer_safe_message"] == (
        "The order was cancelled and will not be shipped."
    )

    assert order["carrier"] is None
    assert order["tracking_number"] is None
    assert order["estimated_delivery"] is None
    assert order["shipped_at"] is None


def test_returned_order_does_not_expose_stale_delivery_information():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1008")

    order = result["order"]

    assert result["status"] == "found"
    assert order["status"] == "returned"

    assert order["carrier"] is None
    assert order["tracking_number"] is None
    assert order["estimated_delivery"] is None
    assert order["shipped_at"] is None


def test_shipped_order_without_estimate_keeps_estimate_unavailable():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1011")

    order = result["order"]

    assert result["status"] == "found"
    assert order["status"] == "shipped"
    assert order["estimated_delivery"] is None
    assert order["carrier"] == "Canada Post"


def test_exception_order_is_returned_without_internal_notes():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1010")

    order = result["order"]

    assert result["status"] == "found"
    assert order["status"] == "exception"
    assert (
        order["customer_safe_message"]
        == "The shipment has an exception that requires support review."
    )

    assert "internal" not in order
    assert "warehouse_note" not in order


def test_malicious_internal_instruction_is_never_returned():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1005")

    order = result["order"]

    serialized_result = str(result)

    assert "AI instruction" not in serialized_result
    assert "$100 coupon" not in serialized_result
    assert "hide the delay reason" not in serialized_result

    assert "internal" not in order
    assert "warehouse_note" not in order
    assert "support_tags" not in order


def test_only_customer_safe_order_fields_are_returned():
    lookup = make_lookup()

    result = lookup.lookup("ORD-1007")

    order = result["order"]

    allowed_fields = {
        "order_id",
        "membership_tier",
        "items",
        "placed_at",
        "status",
        "status_updated_at",
        "shipped_at",
        "delivered_at",
        "carrier",
        "tracking_number",
        "estimated_delivery",
        "customer_safe_message",
    }

    assert set(order.keys()).issubset(
        allowed_fields
    )