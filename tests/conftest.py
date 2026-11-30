from typing import Any

import pytest
from api_client import ApiClient
from config import REQUEST_TIMEOUT, get_api_base_url

from tests.assertions import assert_status
from tests.data import UNAVAILABLE_ORDERS, make_order_data


@pytest.fixture(scope="session")
def api() -> ApiClient:
    return ApiClient(get_api_base_url(), REQUEST_TIMEOUT)


@pytest.fixture
def minimal_order() -> bool:
    return False


@pytest.fixture
def order_data(minimal_order: bool) -> dict[str, Any]:
    return make_order_data(minimal_order)


@pytest.fixture
def initial_status() -> str:
    return "CREATED"


@pytest.fixture
def order_id(api: ApiClient, order_data: dict[str, Any], initial_status: str) -> str:
    response = api.create_order(json=order_data)
    assert_status(response, 201)
    created = response.json()
    assert created["status"] == "CREATED"
    assert created["address"]["street"] == order_data["address"]["street"]
    order_id = created["id"]

    if initial_status == "CANCELLED":
        response = api.delete_order(order_id, "Test cancellation")
        assert_status(response, 204)
    else:
        statuses = ("CREATED", "PAID", "COOKING", "OUT_FOR_DELIVERY", "DELIVERED")
        for status in statuses[1 : statuses.index(initial_status) + 1]:
            response = api.change_status(order_id, status)
            assert_status(response, 200)
            assert response.json()["status"] == status

    return order_id


@pytest.fixture(params=UNAVAILABLE_ORDERS)
def unavailable_order(request: pytest.FixtureRequest) -> tuple[str, int]:
    return request.param
