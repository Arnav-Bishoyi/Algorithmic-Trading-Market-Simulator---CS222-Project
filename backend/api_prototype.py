from threading import Lock
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

from simulation.order import Order as SimulationOrder, Side
from simulation.order_book import OrderBook
from simulation_control_prototype import router as simulation_router, simulation_lifespan

app = FastAPI(title="Stock Exchange API Prototype", lifespan=simulation_lifespan)
app.include_router(simulation_router)


class Order(BaseModel):
    side: Literal["buy", "sell"]
    price: float = Field(gt=0, allow_inf_nan=False)
    quantity: int = Field(gt=0)


orders = []
order_book = OrderBook()
order_lock = Lock()


@app.get("/")
def home():
    return {"message": "Stock Exchange API Prototype"}


@app.post("/orders")
def submit_order(order: Order):
    order_data = order.model_dump()
    with order_lock:
        order_data["id"] = len(orders) + 1
        # The API has no trader identity or simulation clock yet.
        order_book.add_order(SimulationOrder(
            order_id=order_data["id"],
            trader_id=0,
            side=Side(order.side),
            price=order.price,
            quantity=order.quantity,
            timestamp=0,
        ))
        orders.append(order_data)

    return {
        "message": "Order submitted successfully",
        "order": order_data
    }


@app.get("/orders")
def get_orders():
    with order_lock:
        return {"orders": orders.copy()}
