import pytest
from api_client import ApiClient

from tests.assertions import assert_api_error, assert_order_summary, assert_status
from tests.data import make_order_data


@pytest.mark.parametrize("initial_status", ["PAID", "COOKING"])
def test_cancel_paid_or_cooking_order(api: ApiClient, order_id: str) -> None:
    reason = "Ошибка в адресе"
    cancelled = api.delete_order(order_id, reason)

    assert_status(cancelled, 204)
    assert not cancelled.content
    detail = api.get_order(order_id)
    assert_status(detail, 200)
    order = detail.json()
    assert (order["id"], order["status"], order["cancellationReason"]) == (
        order_id,
        "CANCELLED",
        reason,
    )
    listing = api.list_orders()
    assert_status(listing, 200)
    assert_order_summary(listing.json(), order)


@pytest.mark.parametrize("initial_status", ["PAID", "COOKING"])
def test_remove_paid_or_cooking_order(api: ApiClient, order_id: str) -> None:
    removed = api.delete_order(order_id, "Ошибка в адресе", permanent=True)

    assert_status(removed, 204)
    assert not removed.content
    assert_api_error(api.get_order(order_id), 404)
    listing = api.list_orders()
    assert_status(listing, 200)
    assert all(order["id"] != order_id for order in listing.json())


@pytest.mark.parametrize("initial_status", ["DELIVERED"])
@pytest.mark.parametrize("permanent", [False, True], ids=["cancel", "remove"])
def test_delivered_order_cannot_be_cancelled_or_removed(
    api: ApiClient, order_id: str, permanent: bool
) -> None:
    before = api.get_order(order_id)
    assert_status(before, 200)
    order = before.json()
    assert order["status"] == "DELIVERED"

    response = api.delete_order(order_id, "Ошибка в адресе", permanent=permanent)

    assert_api_error(response, 409)
    after = api.get_order(order_id)
    assert_status(after, 200)
    assert after.json() == order
    listing = api.list_orders()
    assert_status(listing, 200)
    assert_order_summary(listing.json(), order)


@pytest.mark.parametrize(
    "reason",
    [
        pytest.param("Ошибка в адресе", id="text"),
        pytest.param("x" * 1000, id="max-length-after-trimming"),
    ],
)
def test_cancel_trims_reason_and_accepts_retry(
    api: ApiClient, order_id: str, reason: str
) -> None:
    cancelled = api.delete_order(order_id, f"  {reason}  ")
    assert_status(cancelled, 204)

    detail = api.get_order(order_id)
    assert_status(detail, 200)
    order = detail.json()
    assert (order["id"], order["status"], order["cancellationReason"]) == (
        order_id,
        "CANCELLED",
        reason,
    )

    assert_status(api.delete_order(order_id, reason), 204)
    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert persisted.json() == order


def test_removing_cancelled_order_does_not_touch_another_order(
    api: ApiClient, order_id: str
) -> None:
    another_created = api.create_order(json=make_order_data(minimal=True))
    assert_status(another_created, 201)
    another_id = another_created.json()["id"]
    assert another_id != order_id
    another_before = api.get_order(another_id)
    assert_status(another_before, 200)
    board_before = api.get_board(another_id)
    assert_status(board_before, 200)

    reason = "Ошибка в адресе"
    assert_status(api.delete_order(order_id, reason), 204)
    assert_status(api.delete_order(order_id, reason, permanent=True), 204)

    assert_api_error(api.get_order(order_id), 404)
    assert_api_error(api.get_board(order_id), 404)
    listing = api.list_orders()
    assert_status(listing, 200)
    summaries = listing.json()
    assert all(order["id"] != order_id for order in summaries)
    assert_order_summary(summaries, another_before.json())
    another_after = api.get_order(another_id)
    assert_status(another_after, 200)
    assert another_after.json() == another_before.json()
    board_after = api.get_board(another_id)
    assert_status(board_after, 200)
    assert board_after.json() == board_before.json()
