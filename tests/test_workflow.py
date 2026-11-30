from typing import Any
from uuid import UUID

import pytest
from api_client import ApiClient

from tests.assertions import (
    assert_api_error,
    assert_order,
    assert_status,
    assert_workflow_step,
)
from tests.data import ORDER_VARIANTS


@pytest.mark.parametrize(("minimal_order", "total"), ORDER_VARIANTS)
def test_create_workflow_order(
    api: ApiClient, order_data: dict[str, Any], total: int
) -> None:
    response = api.create_order(json=order_data, workflow=True)

    assert_status(response, 200)
    body = response.json()
    order_id = body["orderId"]
    assert str(UUID(order_id)) == order_id
    assert_workflow_step(body, order_id, "CREATED", "CreateOrder", "OrderCreated")
    assert body["suggestedNextCommand"] == "ReceivePayment"
    assert body["board"]["totalAmount"] == total
    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert_order(persisted.json(), order_id, "CREATED", order_data, total)


def test_receive_payment(api: ApiClient, order_id: str) -> None:
    response = api.workflow_action(order_id, "payment-received")

    assert_status(response, 200)
    assert_workflow_step(
        response.json(), order_id, "PAID", "ReceivePayment", "PaymentReceived"
    )


@pytest.mark.parametrize("initial_status", ["PAID"])
def test_start_cooking(api: ApiClient, order_id: str) -> None:
    response = api.workflow_action(order_id, "start-cooking")

    assert_status(response, 200)
    assert_workflow_step(
        response.json(), order_id, "COOKING", "StartCooking", "CookingStarted"
    )


@pytest.mark.parametrize("initial_status", ["COOKING"])
def test_assign_courier(api: ApiClient, order_id: str) -> None:
    response = api.workflow_action(order_id, "assign-courier")

    assert_status(response, 200)
    assert_workflow_step(
        response.json(),
        order_id,
        "OUT_FOR_DELIVERY",
        "AssignCourier",
        "CourierAssigned",
    )


@pytest.mark.parametrize("initial_status", ["OUT_FOR_DELIVERY"])
def test_deliver_order(api: ApiClient, order_id: str) -> None:
    response = api.workflow_action(order_id, "deliver")

    assert_status(response, 200)
    assert_workflow_step(
        response.json(), order_id, "DELIVERED", "DeliverOrder", "OrderDelivered"
    )


def assert_workflow_conflict(
    api: ApiClient, order_id: str, action: str, current_status: str
) -> None:
    order_before = api.get_order(order_id)
    assert_status(order_before, 200)
    order = order_before.json()
    assert (order["id"], order["status"]) == (order_id, current_status)
    board_before = api.get_board(order_id)
    assert_status(board_before, 200)

    response = api.workflow_action(order_id, action)

    order_after = api.get_order(order_id)
    assert_status(order_after, 200)
    assert order_after.json() == order
    board_after = api.get_board(order_id)
    assert_status(board_after, 200)
    assert board_after.json() == board_before.json()
    assert_api_error(response, 409)


@pytest.mark.parametrize(
    ("action", "initial_status"),
    [
        ("payment-received", "PAID"),
        ("start-cooking", "CREATED"),
        ("assign-courier", "PAID"),
        ("deliver", "COOKING"),
        ("start-cooking", "CANCELLED"),
    ],
)
def test_workflow_action_rejects_wrong_status(
    api: ApiClient, order_id: str, action: str, initial_status: str
) -> None:
    assert_workflow_conflict(api, order_id, action, initial_status)


@pytest.mark.parametrize(
    ("action", "initial_status", "new_status"),
    [
        ("start-cooking", "PAID", "COOKING"),
        ("deliver", "OUT_FOR_DELIVERY", "DELIVERED"),
    ],
)
def test_workflow_action_cannot_be_repeated(
    api: ApiClient, order_id: str, action: str, new_status: str
) -> None:
    first = api.workflow_action(order_id, action)
    assert_status(first, 200)
    assert first.json()["currentStatus"] == new_status

    assert_workflow_conflict(api, order_id, action, new_status)


@pytest.mark.parametrize(
    "action", ["payment-received", "start-cooking", "assign-courier", "deliver"]
)
def test_workflow_action_rejects_unavailable_order(
    api: ApiClient, action: str, unavailable_order: tuple[str, int]
) -> None:
    order_id, expected = unavailable_order
    response = api.workflow_action(order_id, action)

    assert_api_error(response, expected)


@pytest.mark.parametrize(
    ("initial_status", "flags", "next_command"),
    [
        ("CREATED", (False, False, False, False), "ReceivePayment"),
        ("COOKING", (True, True, False, False), "AssignCourier"),
        ("DELIVERED", (True, True, True, True), "None"),
        ("PAID", (True, False, False, False), "StartCooking"),
        ("OUT_FOR_DELIVERY", (True, True, True, False), "DeliverOrder"),
        ("CANCELLED", (False, False, False, False), "None"),
    ],
    ids=["created", "cooking", "delivered", "paid", "out-for-delivery", "cancelled"],
)
def test_get_board(
    api: ApiClient,
    order_id: str,
    initial_status: str,
    flags: tuple[bool, ...],
    next_command: str,
) -> None:
    response = api.get_board(order_id)

    assert_status(response, 200)
    board = response.json()
    assert board["id"] == order_id
    assert board["currentStatus"] == initial_status
    assert board["totalAmount"] == 32
    assert board["currency"] == "EUR"
    assert board["deliveryZone"] == "CENTER"
    for field, expected in zip(
        ("paymentReceived", "cookingStarted", "courierAssigned", "delivered"), flags
    ):
        assert board[field] is expected
    assert board["nextSuggestedCommand"] == next_command


def test_get_board_rejects_unavailable_order(
    api: ApiClient, unavailable_order: tuple[str, int]
) -> None:
    order_id, expected = unavailable_order
    response = api.get_board(order_id)

    assert_api_error(response, expected)
