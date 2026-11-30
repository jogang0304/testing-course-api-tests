from typing import Any
from uuid import UUID

import pytest
from api_client import ApiClient

from tests.assertions import assert_api_error, assert_order, assert_status
from tests.data import ORDER_VARIANTS


@pytest.mark.parametrize(("minimal_order", "total"), ORDER_VARIANTS)
def test_create_order(api: ApiClient, order_data: dict[str, Any], total: int) -> None:
    response = api.create_order(json=order_data)

    assert_status(response, 201)
    body = response.json()
    order_id = body["id"]
    assert str(UUID(order_id)) == order_id
    assert response.headers["Location"] == f"/orders/{order_id}"
    assert_order(body, order_id, "CREATED", order_data, total)


@pytest.mark.parametrize("workflow", [False, True], ids=["orders", "workflow"])
@pytest.mark.parametrize(
    "changes",
    [
        pytest.param(
            {"items": [{"name": "Маргарита", "size": "SMALL", "qty": 0}]},
            id="zero-qty",
        ),
        pytest.param({"items": []}, id="empty-items"),
        pytest.param(
            {"items": [{"name": "Маргарита", "size": "XL", "qty": 1}]},
            id="unknown-size",
        ),
        pytest.param({"address": None}, id="no-address"),
    ],
)
def test_create_order_rejects_invalid_data(
    api: ApiClient, workflow: bool, order_data: dict[str, Any], changes: dict[str, Any]
) -> None:
    response = api.create_order(json={**order_data, **changes}, workflow=workflow)

    assert_api_error(response, 400)


@pytest.mark.parametrize("workflow", [False, True], ids=["orders", "workflow"])
def test_create_order_rejects_malformed_json(api: ApiClient, workflow: bool) -> None:
    response = api.create_order(
        workflow=workflow,
        data='{"address":',
        headers={"Content-Type": "application/json"},
    )

    assert_api_error(response, 400)


def test_list_orders(api: ApiClient, order_id: str) -> None:
    listed = api.list_orders()

    assert_status(listed, 200)
    matches = [summary for summary in listed.json() if summary["id"] == order_id]
    assert matches == [
        {
            "id": order_id,
            "status": "CREATED",
            "totalAmount": 32,
            "currency": "EUR",
            "deliveryZone": "CENTER",
        }
    ]

    removed = api.delete_order(order_id, "Test", permanent=True)
    assert_status(removed, 204)
    listed = api.list_orders()

    assert_status(listed, 200)
    assert all(summary["id"] != order_id for summary in listed.json())


def test_get_order(api: ApiClient, order_id: str, order_data: dict[str, Any]) -> None:
    response = api.get_order(order_id)

    assert_status(response, 200)
    assert_order(response.json(), order_id, "CREATED", order_data, 32)


def test_get_order_rejects_unavailable_order(
    api: ApiClient, unavailable_order: tuple[str, int]
) -> None:
    order_id, expected = unavailable_order
    response = api.get_order(order_id)

    assert_api_error(response, expected)


def test_change_status(
    api: ApiClient, order_id: str, order_data: dict[str, Any]
) -> None:
    response = api.change_status(order_id, "PAID")

    assert_status(response, 200)
    assert_order(response.json(), order_id, "PAID", order_data, 32)
    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert persisted.json()["status"] == "PAID"


@pytest.mark.parametrize(
    "status", [None, " ", "READY"], ids=["null", "blank", "unknown"]
)
def test_change_status_rejects_invalid_value(
    api: ApiClient, order_id: str, status: str | None
) -> None:
    response = api.change_status(order_id, status)
    persisted = api.get_order(order_id)

    assert_status(persisted, 200)
    assert persisted.json()["status"] == "CREATED"
    assert_api_error(response, 400)


def test_change_status_rejects_unavailable_order(
    api: ApiClient, unavailable_order: tuple[str, int]
) -> None:
    order_id, expected = unavailable_order
    response = api.change_status(order_id, "PAID")

    assert_api_error(response, expected)


@pytest.mark.parametrize(
    ("initial_status", "target_status"),
    [
        ("CREATED", "COOKING"),
        ("COOKING", "PAID"),
        ("DELIVERED", "PAID"),
        ("CANCELLED", "PAID"),
        ("PAID", "DELIVERED"),
        ("COOKING", "COOKING"),
        ("DELIVERED", "CANCELLED"),
    ],
)
def test_forbidden_status_transition(
    api: ApiClient, order_id: str, initial_status: str, target_status: str
) -> None:
    before = api.get_order(order_id)
    assert_status(before, 200)
    order = before.json()
    assert (order["id"], order["status"]) == (order_id, initial_status)

    response = api.change_status(order_id, target_status)
    persisted = api.get_order(order_id)

    assert_status(persisted, 200)
    assert persisted.json() == order
    assert_api_error(response, 409)


@pytest.mark.parametrize("length", [1, 1000])
def test_cancel_order(api: ApiClient, order_id: str, length: int) -> None:
    reason = "x" * length
    response = api.delete_order(order_id, reason)

    assert_status(response, 204)
    assert not response.content
    repeated = api.delete_order(order_id, reason)
    assert_status(repeated, 204)

    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    body = persisted.json()
    assert (body["id"], body["status"], body["cancellationReason"]) == (
        order_id,
        "CANCELLED",
        reason,
    )


@pytest.mark.parametrize("length", [1, 1000])
def test_remove_order(api: ApiClient, order_id: str, length: int) -> None:
    reason = "x" * length
    response = api.delete_order(order_id, reason, permanent=True)

    assert_status(response, 204)
    assert not response.content
    assert_api_error(api.get_order(order_id), 404)
    assert_api_error(api.delete_order(order_id, reason, permanent=True), 404)


@pytest.mark.parametrize("permanent", [False, True], ids=["cancel", "remove"])
@pytest.mark.parametrize(
    "reason",
    [None, "", "   ", "x" * 1001],
    ids=["missing", "empty", "blank", "too-long"],
)
def test_delete_rejects_invalid_reason(
    api: ApiClient, order_id: str, permanent: bool, reason: str | None
) -> None:
    response = api.delete_order(order_id, reason, permanent=permanent)

    assert_api_error(response, 400)
    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    body = persisted.json()
    assert body["status"] == "CREATED"
    assert body["cancellationReason"] is None


@pytest.mark.parametrize("permanent", [False, True], ids=["cancel", "remove"])
def test_delete_rejects_unavailable_order(
    api: ApiClient, unavailable_order: tuple[str, int], permanent: bool
) -> None:
    order_id, expected = unavailable_order
    response = api.delete_order(order_id, "Test", permanent=permanent)

    assert_api_error(response, expected)


@pytest.mark.parametrize("permanent", [False, True], ids=["cancel", "remove"])
def test_delete_rejects_different_cancellation_reason(
    api: ApiClient, order_id: str, permanent: bool
) -> None:
    cancelled = api.delete_order(order_id, "Original reason")
    assert_status(cancelled, 204)

    response = api.delete_order(order_id, "Different reason", permanent=permanent)

    assert_api_error(response, 409)
    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    body = persisted.json()
    assert body["status"] == "CANCELLED"
    assert body["cancellationReason"] == "Original reason"


@pytest.mark.parametrize("permanent", [False, True], ids=["cancel", "remove"])
@pytest.mark.parametrize("initial_status", ["OUT_FOR_DELIVERY"])
def test_delete_rejects_order_out_for_delivery(
    api: ApiClient, order_id: str, permanent: bool
) -> None:
    response = api.delete_order(order_id, "Test", permanent=permanent)

    assert_api_error(response, 409)
    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert persisted.json()["status"] == "OUT_FOR_DELIVERY"


def test_remove_cancelled_order_with_same_reason(api: ApiClient, order_id: str) -> None:
    reason = "Original reason"
    cancelled = api.delete_order(order_id, reason)
    assert_status(cancelled, 204)

    response = api.delete_order(order_id, reason, permanent=True)

    assert_status(response, 204)
    assert_api_error(api.get_order(order_id), 404)
