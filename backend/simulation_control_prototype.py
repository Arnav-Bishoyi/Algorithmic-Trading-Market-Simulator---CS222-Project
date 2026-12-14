import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, model_validator

from simulation.simulation import Simulation, SimulationConfig, SimulationResult
from stock_quotes import QuoteUnavailable, StockQuote, StockQuotes, StockSymbol

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/simulation", tags=["simulation"])
STEP_INTERVAL_SECONDS = 0.05
SimulationState = Literal["stopped", "running", "paused", "completed", "failed"]


class SimulationStartRequest(BaseModel):
    symbol: StockSymbol | None = None
    trader_count: int = Field(gt=0, le=100, description="Total traders. Any slots left after the specified counts go to noise traders.",)
    seed: int = Field(default=0, ge=0)
    num_steps: int = Field(default=200, gt=0, le=1000)
    num_market_makers: int = Field(default=0, ge=0, le=100)
    num_momentum_traders: int = Field(default=0, ge=0, le=100)
    num_value_traders: int = Field(default=0, ge=0, le=100)

    def specified_traders(self) -> int:
        return self.num_market_makers + self.num_momentum_traders + self.num_value_traders

    @model_validator(mode="after")
    def check_trader_counts(self):
        if self.specified_traders() > self.trader_count:
            raise ValueError("Specified agent counts must fit within trader_count")
        return self


class SimulationStatus(BaseModel):
    status: SimulationState
    starting_quote: StockQuote | None = None
    trader_count: int = 0
    seed: int = 0
    steps_completed: int = 0
    num_steps: int = 0


class SimulationController:
    def __init__(self):
        self._simulation: Simulation | None = None
        self._quotes = StockQuotes()
        self._starting_quote: StockQuote | None = None
        self._starting = False
        self._status: SimulationState = "stopped"
        self._running = asyncio.Event()

    def get_state(self) -> SimulationStatus:
        if self._simulation is None:
            return SimulationStatus(status=self._status)

        return SimulationStatus(
            status=self._status,
            starting_quote=self._starting_quote,
            trader_count=len(self._simulation.agents),
            seed=self._simulation.config.seed,
            steps_completed=len(self._simulation.history),
            num_steps=self._simulation.config.num_steps,
        )

    async def start(self, config: SimulationStartRequest) -> SimulationStatus:
        if self._starting:
            raise HTTPException(status_code=409, detail="A simulation is already starting")
        if self._status == "running":
            raise HTTPException(status_code=409, detail="Simulation is already running")

        # Keep the previous run intact until the requested price is available.
        self._starting = True
        try:
            quote = await self._quotes.get(config.symbol) if config.symbol else None
        except QuoteUnavailable as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Could not get a price for {config.symbol}. Retry or choose the $100 simulation.",
            ) from exc
        finally:
            self._starting = False

        self._simulation = Simulation(SimulationConfig(
            initial_price=quote.price if quote else SimulationConfig.initial_price,
            seed=config.seed,
            num_steps=config.num_steps,
            num_noise_traders=config.trader_count - config.specified_traders(),
            num_market_makers=config.num_market_makers,
            num_momentum_traders=config.num_momentum_traders,
            num_value_traders=config.num_value_traders,
        ))
        self._starting_quote = quote
        self._status = "running"
        self._running.set()
        return self.get_state()

    def pause(self) -> SimulationStatus:
        if self._status != "running":
            raise HTTPException(status_code=409, detail="Simulation is not running")
        self._status = "paused"
        self._running.clear()
        return self.get_state()

    def resume(self) -> SimulationStatus:
        if self._starting:
            raise HTTPException(status_code=409, detail="A simulation is already starting")
        if self._status != "paused":
            raise HTTPException(status_code=409, detail="Simulation is not paused")
        self._status = "running"
        self._running.set()
        return self.get_state()

    def get_results(self) -> SimulationResult:
        if self._simulation is None:
            raise HTTPException(status_code=409, detail="Simulation has not started")
        if self._status == "failed":
            raise HTTPException(status_code=409, detail="Simulation failed")
        return self._simulation.result()

    async def advance(self) -> None:
        # The worker and route handlers share one event loop, so a step finishes
        # before a control request or a results read can access the simulation.
        while True:
            await self._running.wait()
            await asyncio.sleep(STEP_INTERVAL_SECONDS)
            simulation = self._simulation
            if self._status != "running" or simulation is None:
                continue

            try:
                simulation.step()
            except Exception:
                logger.exception("Simulation step failed")
                self._status = "failed"
            else:
                if len(simulation.history) < simulation.config.num_steps:
                    continue
                self._status = "completed"
            self._running.clear()


@asynccontextmanager
async def simulation_lifespan(app: FastAPI):
    controller = SimulationController()
    app.state.simulation_controller = controller
    worker = asyncio.create_task(controller.advance())
    try:
        yield
    finally:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker


@router.get("/status", response_model_exclude_none=True)
async def get_simulation_status(request: Request) -> SimulationStatus:
    return request.app.state.simulation_controller.get_state()


@router.post("/start", response_model_exclude_none=True)
async def start_simulation(config: SimulationStartRequest, request: Request) -> SimulationStatus:
    return await request.app.state.simulation_controller.start(config)


@router.post("/pause", response_model_exclude_none=True)
async def pause_simulation(request: Request) -> SimulationStatus:
    return request.app.state.simulation_controller.pause()


@router.post("/resume", response_model_exclude_none=True)
async def resume_simulation(request: Request) -> SimulationStatus:
    return request.app.state.simulation_controller.resume()


@router.get("/results")
async def get_simulation_results(request: Request) -> SimulationResult:
    return request.app.state.simulation_controller.get_results()


app = FastAPI(title="Simulation Control API Prototype", lifespan=simulation_lifespan)
app.include_router(router)
