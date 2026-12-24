"""Tests for order endpoints."""

import pytest


def test_list_orders_paginated_newest_first(client, seed):
    response = client.get("/orders")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1000
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert len(body["items"]) == 20
    timestamps = [order["created_at"] for order in body["items"]]
    assert timestamps == sorted(timestamps, reverse=True)


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
    ],
)
def test_list_orders_paging_validation(client, params):
    response = client.get("/orders", params=params)

    assert response.status_code == 422


def test_get_order_a_1001(client):
    response = client.get("/orders/A-1001")

    assert response.status_code == 200
    assert response.json()["id"] == "A-1001"


def test_get_unknown_order(client):
    response = client.get("/orders/A-999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Order not found"}


@pytest.mark.parametrize(
    ("old_status", "new_status"),
    [
        ("placed", "shipped"),
        ("shipped", "delivered"),
        ("delivered", "returned"),
        ("returned", "refunded"),
    ],
)
def test_valid_forward_transition_succeeds_and_persists(
    client,
    seed,
    old_status,
    new_status,
):
    order_id = next(
        order["id"] for order in seed["orders"] if order["status"] == old_status
    )

    response = client.patch(
        f"/orders/{order_id}/status",
        json={"status": new_status},
    )

    assert response.status_code == 200
    assert response.json()["status"] == new_status
    persisted = client.get(f"/orders/{order_id}")
    assert persisted.status_code == 200
    assert persisted.json()["status"] == new_status


def test_skip_status_step_is_conflict(client, seed):
    order_id = next(
        order["id"] for order in seed["orders"] if order["status"] == "placed"
    )

    response = client.patch(
        f"/orders/{order_id}/status",
        json={"status": "delivered"},
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "Cannot change status from 'placed' to 'delivered'"
    }


def test_moving_backwards_is_conflict(client, seed):
    order_id = next(
        order["id"] for order in seed["orders"] if order["status"] == "shipped"
    )

    response = client.patch(
        f"/orders/{order_id}/status",
        json={"status": "placed"},
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "Cannot change status from 'shipped' to 'placed'"
    }


def test_same_status_is_conflict(client, seed):
    order_id = next(
        order["id"] for order in seed["orders"] if order["status"] == "placed"
    )

    response = client.patch(
        f"/orders/{order_id}/status",
        json={"status": "placed"},
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "Cannot change status from 'placed' to 'placed'"
    }


@pytest.mark.parametrize("new_status", ["placed", "shipped", "delivered", "returned"])
def test_refunded_order_rejects_every_change(client, seed, new_status):
    order_id = next(
        order["id"] for order in seed["orders"] if order["status"] == "refunded"
    )

    response = client.patch(
        f"/orders/{order_id}/status",
        json={"status": new_status},
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": f"Cannot change status from 'refunded' to '{new_status}'"
    }


def test_unknown_status_is_validation_error(client, seed):
    order_id = next(
        order["id"] for order in seed["orders"] if order["status"] == "placed"
    )

    response = client.patch(
        f"/orders/{order_id}/status",
        json={"status": "unknown"},
    )

    assert response.status_code == 422


def test_update_unknown_order(client):
    response = client.patch(
        "/orders/A-999999/status",
        json={"status": "shipped"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Order not found"}
