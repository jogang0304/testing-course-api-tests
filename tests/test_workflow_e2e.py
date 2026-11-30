from typing import Any

import pytest
from api_client import ApiClient

from tests.assertions import assert_order, assert_status
from tests.data import ORDER_VARIANTS


def assert_persisted_board(
    api: ApiClient, body: dict[str, Any], next_command: str
) -> None:
    persisted = api.get_board(body["orderId"])
    assert_status(persisted, 200)
    board = persisted.json()
    assert body["board"] == board
    assert body["suggestedNextCommand"] == board["nextSuggestedCommand"] == next_command


@pytest.mark.parametrize(("minimal_order", "total"), ORDER_VARIANTS)
def test_deliver_order_through_workflow(
    api: ApiClient, order_data: dict[str, Any], total: int
) -> None:
    created = api.create_order(json=order_data, workflow=True)
    assert_status(created, 200)
    body = created.json()
    assert body["currentStatus"] == "CREATED"
    order_id = body["orderId"]
    assert_persisted_board(api, body, "ReceivePayment")
    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert_order(persisted.json(), order_id, "CREATED", order_data, total)

    for action, status, next_command in (
        ("payment-received", "PAID", "StartCooking"),
        ("start-cooking", "COOKING", "AssignCourier"),
        ("assign-courier", "OUT_FOR_DELIVERY", "DeliverOrder"),
        ("deliver", "DELIVERED", "None"),
    ):
        response = api.workflow_action(order_id, action)
        assert_status(response, 200)
        body = response.json()
        assert (body["orderId"], body["currentStatus"]) == (order_id, status)
        assert_persisted_board(api, body, next_command)

    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert_order(persisted.json(), order_id, "DELIVERED", order_data, total)
