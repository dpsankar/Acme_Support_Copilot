"""Tests for order search."""

from datetime import date, datetime

import pytest


def test_search_with_no_filters_returns_total_1000(client):
    response = client.get("/orders/search")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1000
    assert body["page"] == 1
    assert body["page_size"] == 20


def test_status_filter_matches_seed(client, seed):
    status = seed["orders"][0]["status"]
    expected = sum(order["status"] == status for order in seed["orders"])

    response = client.get("/orders/search", params={"status": status})

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_customer_filter_matches_seed(client, seed):
    customer_id = seed["orders"][0]["customer_id"]
    expected = sum(order["customer_id"] == customer_id for order in seed["orders"])

    response = client.get(
        "/orders/search",
        params={"customer_id": customer_id},
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_date_from_filter_matches_seed(client, seed):
    date_from = date.fromisoformat(seed["orders"][0]["created_at"].split("T")[0])
    expected = sum(
        datetime.fromisoformat(order["created_at"]).date() >= date_from
        for order in seed["orders"]
    )

    response = client.get(
        "/orders/search",
        params={"date_from": date_from.isoformat()},
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_date_to_filter_matches_seed(client, seed):
    date_to = date.fromisoformat(seed["orders"][0]["created_at"].split("T")[0])
    expected = sum(
        datetime.fromisoformat(order["created_at"]).date() <= date_to
        for order in seed["orders"]
    )

    response = client.get(
        "/orders/search",
        params={"date_to": date_to.isoformat()},
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_all_filters_combined(client, seed):
    order = seed["orders"][0]
    status = order["status"]
    customer_id = order["customer_id"]
    search_date = date.fromisoformat(order["created_at"].split("T")[0])
    expected = sum(
        candidate["status"] == status
        and candidate["customer_id"] == customer_id
        and datetime.fromisoformat(candidate["created_at"]).date() == search_date
        for candidate in seed["orders"]
    )

    response = client.get(
        "/orders/search",
        params={
            "status": status,
            "customer_id": customer_id,
            "date_from": search_date.isoformat(),
            "date_to": search_date.isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected


def test_date_to_includes_whole_day(client, seed):
    date_to = date.fromisoformat(seed["orders"][0]["created_at"].split("T")[0])
    expected = sum(
        datetime.fromisoformat(order["created_at"]).date() <= date_to
        for order in seed["orders"]
    )

    response = client.get(
        "/orders/search",
        params={"date_to": date_to.isoformat()},
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected
    assert all(
        datetime.fromisoformat(order["created_at"]).date() <= date_to
        for order in response.json()["items"]
    )


def test_date_from_after_date_to(client):
    response = client.get(
        "/orders/search",
        params={"date_from": "2026-09-01", "date_to": "2026-03-01"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "date_from must be on or before date_to"


def test_invalid_status(client):
    response = client.get("/orders/search", params={"status": "unknown"})

    assert response.status_code == 422


def test_malformed_date(client):
    response = client.get("/orders/search", params={"date_from": "not-a-date"})

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
    ],
)
def test_search_paging_validation(client, params):
    response = client.get("/orders/search", params=params)

    assert response.status_code == 422


def test_results_are_newest_first(client):
    response = client.get("/orders/search")

    assert response.status_code == 200
    timestamps = [
        datetime.fromisoformat(order["created_at"])
        for order in response.json()["items"]
    ]
    assert timestamps == sorted(timestamps, reverse=True)


def test_last_page_and_page_past_end(client):
    last_page = client.get(
        "/orders/search",
        params={"page": 50, "page_size": 20},
    )
    past_end = client.get(
        "/orders/search",
        params={"page": 51, "page_size": 20},
    )

    assert last_page.status_code == 200
    assert len(last_page.json()["items"]) == 20
    assert last_page.json()["total"] == 1000
    assert past_end.status_code == 200
    assert past_end.json()["items"] == []
    assert past_end.json()["total"] == 1000


def test_order_lookup_still_works(client):
    response = client.get("/orders/A-1001")

    assert response.status_code == 200
    assert response.json()["id"] == "A-1001"
