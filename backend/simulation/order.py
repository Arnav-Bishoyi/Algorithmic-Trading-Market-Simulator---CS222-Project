from dataclasses import dataclass
from enum import Enum


class Side(Enum):
    BUY = "buy"
    SELL = "sell"


@dataclass
class Order: # Request to trade
    order_id: int
    trader_id: int
    side: Side
    price: float
    quantity: int
    timestamp: int  # which simulation step the order was placed in


@dataclass
class Trade: # What happened when a buy and sell matched
    buy_order_id: int
    sell_order_id: int
    price: float
    quantity: int
    timestamp: int