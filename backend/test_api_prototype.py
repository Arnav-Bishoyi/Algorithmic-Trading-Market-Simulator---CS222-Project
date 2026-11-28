import pytest
from fastapi.testclient import TestClient

import api_prototype
from simulation.order_book import OrderBook

client = TestClient(api_prototype.app)


@pytest.fixture(autouse=True)
def reset_orders(monkeypatch):
    monkeypatch.setattr(api_prototype, "orders", [])
    monkeypatch.setattr(api_prototype, "order_book", OrderBook())


def test_home():
    response = client.get("/")
    assert response.status_code == 200


def test_submit_order():
    response = client.post("/orders", json={
        "side": "buy",
        "price": 150.5,
        "quantity": 10
    })

    assert response.status_code == 200
    assert response.json() == {
        "message": "Order submitted successfully",
        "order": {"id": 1, "side": "buy", "price": 150.5, "quantity": 10},
    }
    assert api_prototype.order_book.best_bid() == 150.5
    assert api_prototype.order_book.orders[1].quantity == 10


def test_get_orders():
    client.post("/orders", json={
        "side": "sell",
        "price": 160,
        "quantity": 5
    })

    response = client.get("/orders")
    assert response.status_code == 200
    assert len(response.json()["orders"]) == 1


def test_crossing_orders_match_in_the_order_book():
    sell = {"side": "sell", "price": 100, "quantity": 5}
    buy = {"side": "buy", "price": 105, "quantity": 8}
    sell_response = client.post("/orders", json=sell)
    buy_response = client.post("/orders", json=buy)

    assert sell_response.status_code == 200
    assert buy_response.status_code == 200
    assert buy_response.json()["order"] == {"id": 2, **buy}

    book = api_prototype.order_book
    assert book.best_ask() is None
    assert book.best_bid() == 105
    assert set(book.orders) == {2}
    assert book.orders[2].quantity == 3

    assert client.get("/orders").json() == {
        "orders": [{"id": 1, **sell}, {"id": 2, **buy}],
    }


@pytest.mark.parametrize("price", [-10, "Infinity"])
def test_invalid_order(price):
    response = client.post("/orders", json={
        "side": "buy",
        "price": price,
        "quantity": 5
    })

    assert response.status_code == 422
    assert api_prototype.order_book.best_bid() is None
    assert client.get("/orders").json() == {"orders": []}
