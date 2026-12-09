
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from api_prototype import app
from simulation.simulation import Simulation, SimulationConfig, SimulationResult


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def wait_for_status(client, predicate):
    deadline = monotonic() + 5
    while True:
        state = client.get("/simulation/status").json()
        if predicate(state):
            return state
        if monotonic() >= deadline:
            pytest.fail(f"Simulation did not reach the expected state: {state}")
        sleep(0.01)


def test_initial_status(client):
    response = client.get("/simulation/status")
    assert response.status_code == 200
    assert response.json()["status"] == "stopped"
    assert client.get("/simulation/results").status_code == 409


def test_start_pause_resume_and_results(client):
    config = {
        "trader_count": 12,
        "seed": 42,
        "num_steps": 30,
        "num_market_makers": 2,
        "num_momentum_traders": 2,
        "num_value_traders": 2,
    }
    response = client.post("/simulation/start", json=config)
    assert response.status_code == 200
    assert response.json() == {
        "status": "running",
        "trader_count": 12,
        "seed": 42,
        "steps_completed": 0,
        "num_steps": 30,
    }
    assert client.post("/simulation/start", json=config).status_code == 409

    wait_for_status(client, lambda state: state["steps_completed"] > 0)
    response = client.post("/simulation/pause")
    assert response.status_code == 200
    paused = response.json()
    assert paused["status"] == "paused"

    snapshot = client.get("/simulation/results").json()
    assert len(snapshot["history"]) == paused["steps_completed"]
    sleep(0.15)
    assert client.get("/simulation/status").json() == paused
    assert client.get("/simulation/results").json() == snapshot

    assert client.post("/simulation/resume").json()["status"] == "running"
    completed = wait_for_status(client, lambda state: state["status"] == "completed")
    assert completed["steps_completed"] == 30
    expected = Simulation(SimulationConfig(
        seed=42,
        num_steps=30,
        num_noise_traders=6,
        num_market_makers=2,
        num_momentum_traders=2,
        num_value_traders=2,
    )).run()
    results = client.get("/simulation/results").json()
    assert results == TypeAdapter(SimulationResult).dump_python(expected, mode="json")
    assert results["trades"]

    restarted = client.post("/simulation/start", json={"trader_count": 5, "seed": 3})
    assert restarted.json() == {
        "status": "running",
        "trader_count": 5,
        "seed": 3,
        "steps_completed": 0,
        "num_steps": 200,
    }


@pytest.mark.parametrize("config", [
    {"trader_count": -2},
    {"trader_count": 2, "num_market_makers": 1, "num_value_traders": 2},
    {"trader_count": 2, "num_steps": 0},
])
def test_invalid_configuration(client, config):
    response = client.post("/simulation/start", json=config)
    assert response.status_code == 422


def test_cannot_pause_or_resume_stopped_simulation(client):
    response = client.post("/simulation/pause")
    assert response.status_code == 409
    assert client.post("/simulation/resume").status_code == 409
