import re
from datetime import datetime
from operator import itemgetter
from typing import Any
from urllib.parse import urlsplit

from requests import Response


def assert_status(response: Response, expected: int) -> None:
    assert response.status_code == expected, (
        f"{response.request.method} {urlsplit(response.url).path}: "
        f"expected HTTP {expected}, got {response.status_code}; {response.text[:500]}"
    )


def assert_api_error(response: Response, expected: int) -> None:
    assert_status(response, expected)
    content_type = response.headers.get("Content-Type", "").partition(";")[0]
    assert content_type.strip().lower() == "application/json"

    body = response.json()
    assert isinstance(body, dict)
    assert type(body["status"]) is int
    assert body["status"] == expected
    assert body["path"] == urlsplit(response.request.url).path
    for field in ("error", "message"):
        assert isinstance(body[field], str) and body[field].strip()

    timestamp = body["timestamp"]
    assert isinstance(timestamp, str)
    match = re.fullmatch(
        r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d{1,9})?(Z|[+-]\d{2}:\d{2})",
        timestamp,
    )
    assert match is not None, f"Invalid error timestamp: {timestamp!r}"
    datetime.strptime(match[1] + match[2], "%Y-%m-%dT%H:%M:%S%z")


def assert_order(
    body: dict[str, Any],
    order_id: str,
    status: str,
    payload: dict[str, Any],
    total: int,
    *,
    delivery_zone: str = "CENTER",
) -> None:
    assert body["id"] == order_id
    assert body["status"] == status
    assert body["address"] == {"apartment": None, **payload["address"]}
    by_item = itemgetter("name", "size", "qty")
    assert sorted(body["items"], key=by_item) == sorted(payload["items"], key=by_item)
    assert body["totalAmount"] == total
    assert body["currency"] == "EUR"
    assert body["deliveryZone"] == delivery_zone
    assert body["cancellationReason"] is None


def assert_order_summary(
    summaries: list[dict[str, Any]], order: dict[str, Any]
) -> None:
    matches = [summary for summary in summaries if summary["id"] == order["id"]]
    fields = ("id", "status", "totalAmount", "currency", "deliveryZone")
    assert matches == [{field: order[field] for field in fields}]


def assert_workflow_step(
    body: dict[str, Any], order_id: str, status: str, command: str, event: str
) -> None:
    assert body["orderId"] == order_id
    assert body["currentStatus"] == status
    assert body["executedCommand"] == command
    assert body["emittedEvent"] == event
    assert body["board"]["id"] == order_id
    assert body["board"]["currentStatus"] == status
