
from fastapi.testclient import TestClient
from api_prototype import app, orders

client = TestClient(app)
git status
git branch --show-current

def setup_function():
    orders.clear()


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
    assert response.json()["order"]["id"] == 1


def test_get_orders():
    client.post("/orders", json={
        "side": "sell",
        "price": 160,
        "quantity": 5
    })

    response = client.get("/orders")
    assert response.status_code == 200
    assert len(response.json()["orders"]) == 1


def test_invalid_order():
    response = client.post("/orders", json={
        "side": "buy",
        "price": -10,
        "quantity": 5
    })

    assert response.status_code == 422
