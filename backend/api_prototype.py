from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import Literal

app = FastAPI(title="Stock Exchange API Prototype")


class Order(BaseModel):
    side: Literal["buy", "sell"]
    price: float = Field(gt=0)
    quantity: int = Field(gt=0)


orders = []


@app.get("/")
def home():
    return {"message": "Stock Exchange API Prototype"}


@app.post("/orders")
def submit_order(order: Order):
    order_data = order.model_dump()
    order_data["id"] = len(orders) + 1
    orders.append(order_data)

    return {
        "message": "Order submitted successfully",
        "order": order_data
    }


@app.get("/orders")
def get_orders():
    return {"orders": orders}
