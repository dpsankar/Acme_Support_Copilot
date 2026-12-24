"""HTTP client for the Acme Support Copilot API."""

import json
import os
from typing import Any

import httpx

API_URL = os.getenv("ACME_API_URL", "http://127.0.0.1:8000")

NEXT_ORDER_STATUS = {
    "placed": "shipped",
    "shipped": "delivered",
    "delivered": "returned",
    "returned": "refunded",
}


class ApiError(Exception):
    """API error with status code and a readable detail."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class AcmeClient:
    """Call all Acme Support Copilot API endpoints."""

    def __init__(self, http: httpx.Client | None = None):
        base_url = os.getenv("ACME_API_URL", API_URL)
        self.http = http or httpx.Client(base_url=base_url, timeout=10)

    @staticmethod
    def _detail(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except (json.JSONDecodeError, ValueError):
            text = response.text.strip()
            return text or "Request failed"

        detail = payload.get("detail") if isinstance(payload, dict) else payload
        if isinstance(detail, str):
            return detail
        if isinstance(detail, list):
            messages = []
            for error in detail:
                if not isinstance(error, dict):
                    messages.append(str(error))
                    continue
                location = error.get("loc", [])
                field = str(location[-1]) if location else "request"
                message = error.get("msg", "Invalid value")
                messages.append(f"{field}: {message}")
            if messages:
                return "; ".join(messages)
        return str(detail) if detail is not None else "Request failed"

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = self.http.request(method, path, params=params, json=json)
        if not response.is_success:
            raise ApiError(response.status_code, self._detail(response))
        payload = response.json()
        return payload if isinstance(payload, dict) else {"items": payload}

    @staticmethod
    def _filters(values: dict[str, Any]) -> dict[str, Any]:
        return {
            key: value
            for key, value in values.items()
            if value is not None and value != ""
        }

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def list_customers(
        self,
        city: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        params = self._filters({"city": city, "page": page, "page_size": page_size})
        return self._request("GET", "/customers", params=params)

    def get_customer(self, customer_id: int) -> dict[str, Any]:
        return self._request("GET", f"/customers/{customer_id}")

    def customer_orders(self, customer_id: int) -> list[dict[str, Any]]:
        payload = self._request("GET", f"/customers/{customer_id}/orders")
        return payload.get("items", [])

    def search_orders(
        self,
        status: str | None = None,
        customer_id: int | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        params = self._filters(
            {
                "status": status,
                "customer_id": customer_id,
                "date_from": date_from,
                "date_to": date_to,
                "page": page,
                "page_size": page_size,
            }
        )
        return self._request("GET", "/orders/search", params=params)

    def get_order(self, order_id: str) -> dict[str, Any]:
        return self._request("GET", f"/orders/{order_id}")

    def update_order_status(
        self,
        order_id: str,
        status: str,
    ) -> dict[str, Any]:
        return self._request(
            "PATCH",
            f"/orders/{order_id}/status",
            json={"status": status},
        )

    def list_tickets(
        self,
        status: str | None = None,
        priority: str | None = None,
        customer_id: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        params = self._filters(
            {
                "status": status,
                "priority": priority,
                "customer_id": customer_id,
                "page": page,
                "page_size": page_size,
            }
        )
        return self._request("GET", "/tickets", params=params)

    def get_ticket(self, ticket_id: int) -> dict[str, Any]:
        return self._request("GET", f"/tickets/{ticket_id}")

    def create_ticket(
        self,
        customer_id: int,
        subject: str,
        message: str,
        order_id: str | None = None,
        channel: str = "email",
        priority: str = "medium",
    ) -> dict[str, Any]:
        payload = {
            "customer_id": customer_id,
            "subject": subject,
            "message": message,
            "channel": channel,
            "priority": priority,
        }
        if order_id is not None:
            payload["order_id"] = order_id
        return self._request("POST", "/tickets", json=payload)

    def update_ticket_status(
        self,
        ticket_id: int,
        status: str,
    ) -> dict[str, Any]:
        return self._request(
            "PATCH",
            f"/tickets/{ticket_id}/status",
            json={"status": status},
        )

    def ticket_counts(self) -> dict[str, int]:
        counts = {}
        for status in ("open", "in_progress", "resolved", "closed"):
            page = self.list_tickets(status=status, page_size=1)
            counts[status] = page["total"]
        return counts
