from typing import Any

import pytest
from api_client import ApiClient

from tests.assertions import assert_api_error, assert_status


@pytest.mark.parametrize("workflow", [False, True], ids=["orders", "workflow"])
@pytest.mark.parametrize("field", ["city", "street", "house", "postcode"])
@pytest.mark.parametrize("omit_field", [True, False], ids=["missing", "blank"])
def test_create_order_requires_nonblank_address_fields(
    api: ApiClient,
    order_data: dict[str, Any],
    workflow: bool,
    field: str,
    omit_field: bool,
) -> None:
    if omit_field:
        del order_data["address"][field]
    else:
        order_data["address"][field] = "   "

    response = api.create_order(json=order_data, workflow=workflow)

    assert_api_error(response, 400)


@pytest.mark.parametrize("workflow", [False, True], ids=["orders", "workflow"])
@pytest.mark.parametrize(
    "invalid_item",
    [
        pytest.param(None, id="null-item"),
        pytest.param({"size": "SMALL", "qty": 1}, id="missing-name"),
        pytest.param(
            {"name": "Пеперони", "size": "LARGE", "qty": -1},
            id="negative-qty",
        ),
    ],
)
def test_invalid_second_item_does_not_create_order(
    api: ApiClient,
    order_data: dict[str, Any],
    workflow: bool,
    invalid_item: dict[str, Any] | None,
) -> None:
    before = api.list_orders()
    assert_status(before, 200)
    order_data["items"] = [order_data["items"][0], invalid_item]

    response = api.create_order(json=order_data, workflow=workflow)

    assert_api_error(response, 400)
    after = api.list_orders()
    assert_status(after, 200)
    assert {order["id"] for order in after.json()} == {
        order["id"] for order in before.json()
    }
