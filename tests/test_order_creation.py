from typing import Any

import pytest
from api_client import ApiClient

from tests.assertions import assert_order, assert_order_summary, assert_status


def test_order_total_for_same_pizza_in_all_sizes(
    api: ApiClient, order_data: dict[str, Any]
) -> None:
    order_data["items"] = [
        {"name": "Маргарита", "size": "SMALL", "qty": 2},
        {"name": "Маргарита", "size": "MEDIUM", "qty": 3},
        {"name": "Маргарита", "size": "LARGE", "qty": 4},
    ]

    created = api.create_order(json=order_data)
    assert_status(created, 201)
    body = created.json()
    order_id = body["id"]
    assert_order(body, order_id, "CREATED", order_data, 94)

    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert_order(persisted.json(), order_id, "CREATED", order_data, 94)


@pytest.mark.parametrize(
    ("postcode", "zone"),
    [
        ("0999", "OUTSKIRTS"),
        ("1000", "CENTER"),
        ("1199", "CENTER"),
        ("1200", "OUTSKIRTS"),
    ],
)
def test_delivery_zone_at_postcode_boundary(
    api: ApiClient, order_data: dict[str, Any], postcode: str, zone: str
) -> None:
    order_data["address"]["postcode"] = postcode
    created = api.create_order(json=order_data)
    assert_status(created, 201)
    order = created.json()
    order_id = order["id"]
    assert_order(order, order_id, "CREATED", order_data, 32, delivery_zone=zone)

    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert_order(
        persisted.json(), order_id, "CREATED", order_data, 32, delivery_zone=zone
    )
    listed = api.list_orders()
    assert_status(listed, 200)
    assert_order_summary(listed.json(), order)


def test_pizza_name_and_size_are_normalized(
    api: ApiClient, order_data: dict[str, Any]
) -> None:
    order_data["items"] = [{"name": "  Маргарита  ", "size": " mEdIuM ", "qty": 1}]
    expected = {
        **order_data,
        "items": [{"name": "Маргарита", "size": "MEDIUM", "qty": 1}],
    }

    created = api.create_order(json=order_data)
    assert_status(created, 201)
    order = created.json()
    order_id = order["id"]
    assert_order(order, order_id, "CREATED", expected, 10)

    persisted = api.get_order(order_id)
    assert_status(persisted, 200)
    assert_order(persisted.json(), order_id, "CREATED", expected, 10)


def test_created_order_can_be_read_from_location(
    api: ApiClient, order_data: dict[str, Any]
) -> None:
    created = api.create_order(json=order_data)
    assert_status(created, 201)
    order = created.json()
    order_id = order["id"]
    location = created.headers["Location"]
    assert location == f"/orders/{order_id}"
    assert_order(order, order_id, "CREATED", order_data, 32)

    persisted = api.get_order_by_location(location)
    assert_status(persisted, 200)
    assert_order(persisted.json(), order_id, "CREATED", order_data, 32)
