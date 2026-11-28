from dataclasses import dataclass
from typing import List

import numpy as np

from simulation.order import Side
from simulation.order_book import OrderBook


@dataclass
class OrderRequest:
    """What an agent wants to do. The simulation loop turns this into an Order."""
    side: Side
    price: float
    quantity: int


class Agent:
    """Base class: every trader type implements decide()."""

    def __init__(self, trader_id: int) -> None:
        self.trader_id = trader_id

    def decide(self, step: int, book: OrderBook, reference_price: float,
               rng: np.random.Generator) -> List[OrderRequest]:
        raise NotImplementedError


class NoiseTrader(Agent):
    """Trades randomly: random side, random size, price near the current price."""

    def __init__(self, trader_id: int, trade_prob: float = 0.5,
                 price_spread: float = 0.5, max_quantity: int = 10,
                 tick: float = 0.01) -> None:
        super().__init__(trader_id)
        self.trade_prob = trade_prob      # chance of acting on a given step
        self.price_spread = price_spread  # how far from the reference price orders land
        self.max_quantity = max_quantity
        self.tick = tick                  # smallest allowed price increment

    def decide(self, step: int, book: OrderBook, reference_price: float,
               rng: np.random.Generator) -> List[OrderRequest]:
        if rng.random() > self.trade_prob:
            return []  # sit this step out

        side = Side.BUY if rng.random() < 0.5 else Side.SELL
        price = round(reference_price + rng.normal(0, self.price_spread), 2)
        price = max(price, self.tick)  # prices must stay positive
        quantity = int(rng.integers(1, self.max_quantity + 1))
        return [OrderRequest(side=side, price=price, quantity=quantity)]