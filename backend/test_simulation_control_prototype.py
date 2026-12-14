
from datetime import datetime, timezone
from time import monotonic, sleep

import httpx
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
    {"trader_count": 2, "symbol": "UNKNOWN"},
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


@pytest.fixture
def quote_feed(monkeypatch):
    meta = {
        "symbol": "AAPL",
        "currency": "USD",
        "regularMarketPrice": 187.25,
        "regularMarketTime": int(datetime.now(timezone.utc).timestamp()),
    }
    calls = []

    async def get(self, url, **kwargs):
        calls.append(url)
        return httpx.Response(
            200, request=httpx.Request("GET", url),
            json={"chart": {"result": [{"meta": meta}]}},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    return meta, calls


def test_stock_start_uses_quote_and_keeps_simulating_locally(client, quote_feed):
    meta, calls = quote_feed
    config = {"symbol": "AAPL", "trader_count": 10, "num_steps": 4, "num_value_traders": 2}
    response = client.post("/simulation/start", json=config)
    assert response.status_code == 200
    quote = response.json()["starting_quote"]
    assert quote["symbol"] == "AAPL"
    assert quote["price"] == 187.25
    assert datetime.fromisoformat(quote["as_of"].replace("Z", "+00:00")).timestamp() == meta["regularMarketTime"]
    state = wait_for_status(client, lambda state: state["status"] == "completed")
    assert state["starting_quote"] == quote
    expected = Simulation(SimulationConfig(
        initial_price=187.25, num_steps=4, num_noise_traders=8, num_value_traders=2,
    )).run()
    assert client.get("/simulation/results").json() == TypeAdapter(SimulationResult).dump_python(expected, mode="json")

    # An immediate restart reuses the same quote. A fixed-price run clears it.
    assert client.post("/simulation/start", json=config).json()["starting_quote"] == quote
    client.post("/simulation/pause")
    fixed = client.post("/simulation/start", json={"trader_count": 1, "num_steps": 1})
    assert "starting_quote" not in fixed.json()
    wait_for_status(client, lambda state: state["status"] == "completed")
    assert client.get("/simulation/results").json()["history"][0]["price"] == 100
    assert len(calls) == 1
    assert calls[0].endswith("/AAPL")


@pytest.mark.parametrize("invalid", [
    {"currency": "EUR"}, {"symbol": "MSFT"}, {"regularMarketPrice": None},
    {"regularMarketPrice": -1}, {"regularMarketTime": None},
])
def test_invalid_quote_does_not_replace_paused_run(client, quote_feed, invalid):
    meta, _ = quote_feed
    meta.update(invalid)
    client.post("/simulation/start", json={"trader_count": 2})
    paused = client.post("/simulation/pause").json()
    response = client.post("/simulation/start", json={"symbol": "AAPL", "trader_count": 5})
    assert response.status_code == 503
    assert client.get("/simulation/status").json() == paused
    assert client.post("/simulation/resume").status_code == 200


def test_quote_timeout_allows_offline_start(client, monkeypatch):
    async def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(httpx.AsyncClient, "get", timeout)
    response = client.post("/simulation/start", json={"symbol": "NVDA", "trader_count": 1})
    assert response.status_code == 503
    assert "NVDA" in response.json()["detail"]
    assert client.post("/simulation/start", json={"trader_count": 1}).status_code == 200
