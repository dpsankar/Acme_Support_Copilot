"""Tests for customer endpoints."""


def test_default_customer_paging(client):
    response = client.get("/customers")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 200
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert len(body["items"]) == 20


def test_customer_paging_limits(client):
    assert client.get("/customers?page_size=101").status_code == 422
    assert client.get("/customers?page_size=0").status_code == 422
    assert client.get("/customers?page=0").status_code == 422


def test_customer_city_filter(client, seed):
    city = seed["customers"][0]["city"]
    expected = sum(customer["city"] == city for customer in seed["customers"])

    response = client.get("/customers", params={"city": city})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == expected
    assert all(customer["city"] == city for customer in body["items"])


def test_get_one_customer(client, seed):
    expected = seed["customers"][0]

    response = client.get(f"/customers/{expected['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == expected["id"]
    assert response.json()["email"] == expected["email"]


def test_get_unknown_customer(client):
    response = client.get("/customers/999999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Customer not found"}


def test_customer_orders_newest_first(client, seed):
    customer_id = seed["orders"][0]["customer_id"]
    expected = [
        order for order in seed["orders"] if order["customer_id"] == customer_id
    ]

    response = client.get(f"/customers/{customer_id}/orders")

    assert response.status_code == 200
    orders = response.json()
    assert orders
    assert all(order["customer_id"] == customer_id for order in orders)
    timestamps = [order["created_at"] for order in orders]
    assert timestamps == sorted(timestamps, reverse=True)
    assert len(orders) == len(expected)


def test_customer_orders_unknown_customer(client):
    response = client.get("/customers/999999/orders")

    assert response.status_code == 404
    assert response.json() == {"detail": "Customer not found"}
