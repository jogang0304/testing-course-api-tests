from typing import Any

from api_client import ApiClient

from tests.assertions import assert_order, assert_order_summary, assert_status


def assert_order_views(
    api: ApiClient, order_id: str, status: str, order_data: dict[str, Any]
) -> None:
    detail = api.get_order(order_id)
    assert_status(detail, 200)
    order = detail.json()
    assert_order(order, order_id, status, order_data, 32)

    listing = api.list_orders()
    assert_status(listing, 200)
    assert_order_summary(listing.json(), order)

    board_response = api.get_board(order_id)
    assert_status(board_response, 200)
    board = board_response.json()
    assert (board["id"], board["currentStatus"]) == (order_id, status)
    for field in ("totalAmount", "currency", "deliveryZone"):
        assert board[field] == order[field]


def test_order_lifecycle_can_alternate_between_workflow_and_patch(
    api: ApiClient, order_id: str, order_data: dict[str, Any]
) -> None:
    assert_order_views(api, order_id, "CREATED", order_data)

    assert_status(api.workflow_action(order_id, "payment-received"), 200)
    assert_order_views(api, order_id, "PAID", order_data)

    assert_status(api.change_status(order_id, "COOKING"), 200)
    assert_order_views(api, order_id, "COOKING", order_data)

    assert_status(api.workflow_action(order_id, "assign-courier"), 200)
    assert_order_views(api, order_id, "OUT_FOR_DELIVERY", order_data)

    assert_status(api.change_status(order_id, "DELIVERED"), 200)
    assert_order_views(api, order_id, "DELIVERED", order_data)
