from typing import Any

import requests
from requests import Response

_ORDERS_PATH = "/orders"
_WORKFLOW_PATH = "/seminar/workflow/orders"


class ApiClient:
    def __init__(self, base_url: str, timeout: int) -> None:
        self._base_url = base_url
        self._timeout = timeout

    def _request(self, method: str, path: str, **options: Any) -> Response:
        return requests.request(
            method, f"{self._base_url}{path}", timeout=self._timeout, **options
        )

    def create_order(self, *, workflow: bool = False, **options: Any) -> Response:
        path = _WORKFLOW_PATH if workflow else _ORDERS_PATH
        return self._request("POST", path, **options)

    def list_orders(self) -> Response:
        return self._request("GET", _ORDERS_PATH)

    def get_order(self, order_id: str) -> Response:
        return self._request("GET", f"{_ORDERS_PATH}/{order_id}")

    def get_order_by_location(self, location: str) -> Response:
        return self._request("GET", location)

    def change_status(self, order_id: str, status: str | None) -> Response:
        return self._request(
            "PATCH", f"{_ORDERS_PATH}/{order_id}/status", json={"status": status}
        )

    def delete_order(
        self, order_id: str, reason: str | None, *, permanent: bool = False
    ) -> Response:
        suffix = "/remove" if permanent else ""
        return self._request(
            "DELETE", f"{_ORDERS_PATH}/{order_id}{suffix}", params={"reason": reason}
        )

    def workflow_action(self, order_id: str, action: str) -> Response:
        return self._request("POST", f"{_WORKFLOW_PATH}/{order_id}/{action}")

    def get_board(self, order_id: str) -> Response:
        return self._request("GET", f"{_WORKFLOW_PATH}/{order_id}/board")
