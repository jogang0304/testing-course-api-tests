from typing import Any
from uuid import uuid4

import pytest

ORDER_VARIANTS = (
    pytest.param(False, 32, id="regular"),
    pytest.param(True, 8, id="minimum"),
)

UNAVAILABLE_ORDERS = (
    pytest.param(("not-a-uuid", 400), id="invalid-id"),
    pytest.param((str(uuid4()), 404), id="missing-order"),
)


def make_order_data(minimal: bool) -> dict[str, Any]:
    address = {
        "city": "Москва",
        "street": f"API-autotest-{uuid4()}",
        "house": "1",
        "postcode": "111111",
    }
    if minimal:
        return {
            "address": address,
            "items": [{"name": "Маргарита", "size": "SMALL", "qty": 1}],
        }

    return {
        "address": {**address, "apartment": "12"},
        "items": [
            {"name": "Маргарита", "size": "MEDIUM", "qty": 2},
            {"name": "Пеперони", "size": "LARGE", "qty": 1},
        ],
    }
