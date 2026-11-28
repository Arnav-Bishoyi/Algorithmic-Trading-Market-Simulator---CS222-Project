
from fastapi.testclient import TestClient
from backend.simulation_control_prototype import app, controller

client = TestClient(app)


def setup_function():
    controller.status = "stopped"
    controller.trader_count = 0
    controller.seed = 0


def test_initial_status():
    response = client.get("/simulation/status")
    assert response.status_code == 200
    assert response.json()["status"] == "stopped"


def test_start_and_pause():
    response = client.post("/simulation/start", json={
        "trader_count": 5,
        "seed": 42,
    })
    assert response.status_code == 200
    assert response.json()["status"] == "running"
    assert response.json()["trader_count"] == 5

    response = client.get("/simulation/status")
    assert response.json()["seed"] == 42

    response = client.post("/simulation/pause")
    assert response.status_code == 200
    assert response.json()["status"] == "paused"


def test_invalid_configuration():
    response = client.post("/simulation/start", json={
        "trader_count": -2,
        "seed": 42,
    })
    assert response.status_code == 422


def test_cannot_pause_stopped_simulation():
    response = client.post("/simulation/pause")
    assert response.status_code == 409
