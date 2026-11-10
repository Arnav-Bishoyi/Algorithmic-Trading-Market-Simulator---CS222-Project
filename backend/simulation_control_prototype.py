
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Simulation Control API Prototype")


class SimulationConfig(BaseModel):
    trader_count: int = Field(gt=0, le=100)
    seed: int = Field(default=0, ge=0)


class MockSimulationController:
    def __init__(self):
        self.status = "stopped"
        self.trader_count = 0
        self.seed = 0

    def get_state(self):
        return {
            "status": self.status,
            "trader_count": self.trader_count,
            "seed": self.seed,
        }

    def start(self, config):
        self.status = "running"
        self.trader_count = config.trader_count
        self.seed = config.seed
        return self.get_state()

    def pause(self):
        self.status = "paused"
        return self.get_state()


controller = MockSimulationController()


@app.get("/simulation/status")
def get_simulation_status():
    return controller.get_state()


@app.post("/simulation/start")
def start_simulation(config: SimulationConfig):
    return controller.start(config)


@app.post("/simulation/pause")
def pause_simulation():
    if controller.status != "running":
        raise HTTPException(
            status_code=409,
            detail="Simulation is not running"
        )
    return controller.pause()