"""Tests for the Acme Support Copilot HTTP client."""

from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from ui.api_client import AcmeClient, ApiError


def test_ticket_counts_match_seed(client, seed):
    acme = AcmeClient(client)

    counts = acme.ticket_counts()
    expected = {
        status: sum(ticket["status"] == status for ticket in seed["tickets"])
        for status in ("open", "in_progress", "resolved", "closed")
    }

    assert counts == expected


def test_empty_filters_are_not_sent(client):
    acme = AcmeClient(client)

    assert acme.list_customers(city="", page_size=20)["total"] == 200
    assert (
        acme.search_orders(
            status=None,
            customer_id=None,
            date_from=None,
            date_to=None,
        )["total"]
        == 1000
    )
    assert (
        acme.list_tickets(
            status="",
            priority="",
            customer_id=None,
        )["total"]
        == 300
    )


def test_404_carries_order_detail(client):
    acme = AcmeClient(client)

    with pytest.raises(ApiError) as exc:
        acme.get_order("A-999999")

    assert exc.value.status_code == 404
    assert exc.value.detail == "Order not found"


def test_422_detail_names_field(client, seed):
    acme = AcmeClient(client)
    customer_id = seed["customers"][0]["id"]

    with pytest.raises(ApiError) as exc:
        acme.create_ticket(
            customer_id=customer_id,
            subject="No",
            message="Valid message",
        )

    assert exc.value.status_code == 422
    assert "subject" in exc.value.detail


def test_close_ticket_then_reopen_returns_409(client, seed):
    acme = AcmeClient(client)
    ticket_id = next(
        ticket["id"] for ticket in seed["tickets"] if ticket["status"] == "open"
    )

    assert acme.update_ticket_status(ticket_id, "closed")["status"] == "closed"

    with pytest.raises(ApiError) as exc:
        acme.update_ticket_status(ticket_id, "open")

    assert exc.value.status_code == 409
    assert exc.value.detail == "Closed tickets cannot be reopened"


def test_client_default_can_be_constructed():
    acme = AcmeClient()
    assert isinstance(acme.http, httpx.Client)


def test_streamlit_app_connection_error(monkeypatch):
    monkeypatch.setenv("ACME_API_URL", "http://127.0.0.1:1")

    app_path = Path(__file__).resolve().parent.parent / "ui" / "streamlit_app.py"
    app = AppTest.from_file(app_path)
    app.run()

    assert not app.exception
    errors = "\n".join(error.value for error in app.error)
    assert "Cannot reach the API" in errors
