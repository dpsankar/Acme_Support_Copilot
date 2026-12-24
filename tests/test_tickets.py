"""Tests for support ticket endpoints."""

import pytest


def test_create_ticket_without_order_defaults(client, seed):
    customer_id = seed["customers"][0]["id"]

    response = client.post(
        "/tickets",
        json={
            "customer_id": customer_id,
            "subject": "Need help",
            "message": "Please help with my account",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "open"
    assert body["channel"] == "email"
    assert body["priority"] == "medium"
    assert body["order_id"] is None


def test_create_ticket_with_customer_order(client, seed):
    order = seed["orders"][0]

    response = client.post(
        "/tickets",
        json={
            "customer_id": order["customer_id"],
            "order_id": order["id"],
            "subject": "Delivery issue",
            "message": "Where is my order?",
        },
    )

    assert response.status_code == 201
    assert response.json()["order_id"] == order["id"]


def test_create_ticket_unknown_customer(client):
    response = client.post(
        "/tickets",
        json={
            "customer_id": 999999,
            "subject": "Delivery issue",
            "message": "Where is my order?",
        },
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Customer not found"}


def test_create_ticket_unknown_order(client, seed):
    customer_id = seed["customers"][0]["id"]

    response = client.post(
        "/tickets",
        json={
            "customer_id": customer_id,
            "order_id": "A-999999",
            "subject": "Delivery issue",
            "message": "Where is my order?",
        },
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Order not found for this customer"}


def test_create_ticket_order_belongs_to_different_customer(client, seed):
    customer_id = seed["customers"][0]["id"]
    order = next(
        order for order in seed["orders"] if order["customer_id"] != customer_id
    )

    response = client.post(
        "/tickets",
        json={
            "customer_id": customer_id,
            "order_id": order["id"],
            "subject": "Delivery issue",
            "message": "Where is my order?",
        },
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Order not found for this customer"}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("subject", "No"),
        ("message", "Tiny"),
        ("channel", "fax"),
        ("priority", "urgent"),
    ],
)
def test_create_ticket_validation_errors(client, seed, field, value):
    payload = {
        "customer_id": seed["customers"][0]["id"],
        "subject": "Valid subject",
        "message": "Valid message",
    }
    payload[field] = value

    response = client.post("/tickets", json=payload)

    assert response.status_code == 422


def test_new_ticket_appears_first_for_customer(client, seed):
    customer_id = seed["customers"][0]["id"]
    created = client.post(
        "/tickets",
        json={
            "customer_id": customer_id,
            "subject": "Newest ticket",
            "message": "This should appear first",
        },
    )

    response = client.get(
        "/tickets",
        params={"customer_id": customer_id},
    )

    assert created.status_code == 201
    assert response.status_code == 200
    assert response.json()["items"][0]["id"] == created.json()["id"]


def test_status_filter_matches_seed(client, seed):
    status = seed["tickets"][0]["status"]
    expected = sum(ticket["status"] == status for ticket in seed["tickets"])

    response = client.get("/tickets", params={"status": status})

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_priority_filter_matches_seed(client, seed):
    priority = seed["tickets"][0]["priority"]
    expected = sum(ticket["priority"] == priority for ticket in seed["tickets"])

    response = client.get("/tickets", params={"priority": priority})

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_customer_filter_matches_seed(client, seed):
    customer_id = seed["tickets"][0]["customer_id"]
    expected = sum(ticket["customer_id"] == customer_id for ticket in seed["tickets"])

    response = client.get(
        "/tickets",
        params={"customer_id": customer_id},
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_combined_ticket_filters(client, seed):
    ticket = seed["tickets"][0]
    expected = sum(
        candidate["status"] == ticket["status"]
        and candidate["priority"] == ticket["priority"]
        and candidate["customer_id"] == ticket["customer_id"]
        for candidate in seed["tickets"]
    )

    response = client.get(
        "/tickets",
        params={
            "status": ticket["status"],
            "priority": ticket["priority"],
            "customer_id": ticket["customer_id"],
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_invalid_ticket_status_filter(client):
    response = client.get("/tickets", params={"status": "unknown"})

    assert response.status_code == 422


def test_invalid_ticket_priority_filter(client):
    response = client.get("/tickets", params={"priority": "urgent"})

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
    ],
)
def test_ticket_queue_paging_validation(client, params):
    response = client.get("/tickets", params=params)

    assert response.status_code == 422


def test_get_one_ticket(client, seed):
    ticket_id = seed["tickets"][0]["id"]

    response = client.get(f"/tickets/{ticket_id}")

    assert response.status_code == 200
    assert response.json()["id"] == ticket_id


def test_get_unknown_ticket(client):
    response = client.get("/tickets/999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Ticket not found"}


def test_ticket_status_progression(client, seed):
    ticket_id = next(
        ticket["id"] for ticket in seed["tickets"] if ticket["status"] == "open"
    )

    for status in ("in_progress", "resolved", "closed"):
        response = client.patch(
            f"/tickets/{ticket_id}/status",
            json={"status": status},
        )
        assert response.status_code == 200
        assert response.json()["status"] == status


@pytest.mark.parametrize(
    "new_status",
    ["open", "in_progress", "resolved", "closed"],
)
def test_closed_ticket_rejects_every_change(client, seed, new_status):
    ticket_id = seed["tickets"][0]["id"]
    closed = client.patch(
        f"/tickets/{ticket_id}/status",
        json={"status": "closed"},
    )
    assert closed.status_code == 200

    response = client.patch(
        f"/tickets/{ticket_id}/status",
        json={"status": new_status},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Closed tickets cannot be reopened"}


def test_unknown_ticket_status_value(client, seed):
    ticket_id = seed["tickets"][0]["id"]

    response = client.patch(
        f"/tickets/{ticket_id}/status",
        json={"status": "unknown"},
    )

    assert response.status_code == 422


def test_update_unknown_ticket(client):
    response = client.patch(
        "/tickets/999999/status",
        json={"status": "open"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Ticket not found"}
