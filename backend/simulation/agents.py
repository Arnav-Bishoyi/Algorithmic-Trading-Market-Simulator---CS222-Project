from dataclasses import dataclass
from typing import List, Sequence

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

    def cancels(self, book: OrderBook) -> List[int]:
        """IDs of this agent's resting orders it wants to cancel. Default: none."""
        return []

    def decide(self, step: int, book: OrderBook, reference_price: float,
               rng: np.random.Generator, inventory: int = 0,
               price_history: Sequence[float] = ()) -> List[OrderRequest]:
        raise NotImplementedError


class NoiseTrader(Agent):
    """Trades randomly: random side, random size, price near the current price."""

    def __init__(self, trader_id: int, trade_prob: float = 0.5,
                 price_spread: float = 0.5, max_quantity: int = 10,
                 tick: float = 0.01) -> None:
        super().__init__(trader_id)
        self.trade_prob = trade_prob
        self.price_spread = price_spread
        self.max_quantity = max_quantity
        self.tick = tick

    def decide(self, step: int, book: OrderBook, reference_price: float,
               rng: np.random.Generator, inventory: int = 0,
               price_history: Sequence[float] = ()) -> List[OrderRequest]:
        if rng.random() > self.trade_prob:
            return []

        side = Side.BUY if rng.random() < 0.5 else Side.SELL
        price = round(reference_price + rng.normal(0, self.price_spread), 2)
        price = max(price, self.tick)
        quantity = int(rng.integers(1, self.max_quantity + 1))
        return [OrderRequest(side=side, price=price, quantity=quantity)]


class MarketMaker(Agent):
    """Always quotes a bid and an ask around the reference price.

    Each step it cancels its old quotes and posts fresh ones. When it holds
    too many shares (inventory > 0) it shifts both quotes down so it is more
    likely to sell; when it is short it shifts them up.
    """

    def __init__(self, trader_id: int, half_spread: float = 0.1,
                 quantity: int = 5, skew: float = 0.01,
                 tick: float = 0.01) -> None:
        super().__init__(trader_id)
        self.half_spread = half_spread  # distance of each quote from the reference
        self.quantity = quantity        # size of each quote

        # ex: if agent has bought up a lot of shares, it doesn't want to keep buying, since if price drops it loses more money (so shifts its quotes down to sell more and buy less) and vice versa for shorting
        # goal is to earn the spread not to speculate price direction
        self.skew = skew                
        self.tick = tick

    def cancels(self, book: OrderBook) -> List[int]:
        return [oid for oid, o in book.orders.items() if o.trader_id == self.trader_id]

    def decide(self, step: int, book: OrderBook, reference_price: float,
               rng: np.random.Generator, inventory: int = 0,
               price_history: Sequence[float] = ()) -> List[OrderRequest]:
        center = reference_price - self.skew * inventory
        bid = round(center - self.half_spread, 2)
        ask = round(center + self.half_spread, 2)
        bid = max(bid, self.tick)
        ask = max(ask, round(bid + self.tick, 2))  # ask must stay above bid
        return [
            OrderRequest(side=Side.BUY, price=bid, quantity=self.quantity),
            OrderRequest(side=Side.SELL, price=ask, quantity=self.quantity),
        ]


class MomentumTrader(Agent):
    """Trend follower: buys after the price has risen, sells after it has fallen.

    It compares the latest price with the price `lookback` steps ago. If the
    change is bigger than `threshold` (as a fraction, 0.002 = 0.2%) it trades
    in that direction. Its orders are priced slightly through the reference
    price (`aggression`), so they fill right away instead of waiting.
    """

    def __init__(self, trader_id: int, lookback: int = 5, threshold: float = 0.002,
                 aggression: float = 0.2, max_quantity: int = 10,
                 tick: float = 0.01) -> None:
        super().__init__(trader_id)
        self.lookback = lookback
        self.threshold = threshold
        self.aggression = aggression
        self.max_quantity = max_quantity
        self.tick = tick

    def decide(self, step: int, book: OrderBook, reference_price: float,
               rng: np.random.Generator, inventory: int = 0,
               price_history: Sequence[float] = ()) -> List[OrderRequest]:
        if len(price_history) <= self.lookback:
            return []  # not enough history yet

        past = price_history[-1 - self.lookback] # lookback steps ago price
        recent_return = (price_history[-1] - past) / past
        if recent_return > self.threshold:
            side, price = Side.BUY, reference_price + self.aggression
        elif recent_return < -self.threshold:
            side, price = Side.SELL, reference_price - self.aggression
        else:
            return []  # no clear trend

        price = max(round(price, 2), self.tick)
        quantity = int(rng.integers(1, self.max_quantity + 1))
        return [OrderRequest(side=side, price=price, quantity=quantity)]


class ValueTrader(Agent):
    """Trades toward a fair value: buys when the price is below it, sells when above.

    If the reference price is more than `threshold` (as a fraction) away from
    `fair_value`, it trades back toward fair value. The further the price has
    drifted, the bigger its orders get (up to `max_size_multiplier` times the
    normal size), so it pushes back harder against runaway trends. Its orders
    are priced slightly through the reference price (`aggression`) so they fill
    right away.
    """

    def __init__(self, trader_id: int, fair_value: float = 100.0,
                 threshold: float = 0.002, aggression: float = 0.2,
                 max_quantity: int = 10, size_scale: float = 0.01,
                 max_size_multiplier: float = 6.0, tick: float = 0.01) -> None:
        super().__init__(trader_id)
        self.fair_value = fair_value
        self.threshold = threshold
        self.aggression = aggression
        self.max_quantity = max_quantity # largest "base" order size (before scaling up for mispricing)
        self.size_scale = size_scale                  # each size_scale of mispricing adds 1x to the size
        self.max_size_multiplier = max_size_multiplier
        self.tick = tick

    def decide(self, step: int, book: OrderBook, reference_price: float,
               rng: np.random.Generator, inventory: int = 0,
               price_history: Sequence[float] = ()) -> List[OrderRequest]:
        gap = (self.fair_value - reference_price) / self.fair_value # positive when fair value is above reference price (cheap and buy), negative when fair value is below reference price (expensive and sell)
        if gap > self.threshold:  # price is below fair value: cheap, so buy
            side, price = Side.BUY, reference_price + self.aggression
        elif gap < -self.threshold:  # price is above fair value: expensive, so sell
            side, price = Side.SELL, reference_price - self.aggression
        else:
            return []  # close enough to fair value

        multiplier = min(self.max_size_multiplier, 1 + abs(gap) / self.size_scale)
        base = int(rng.integers(1, self.max_quantity + 1))
        quantity = max(1, int(base * multiplier))
        price = max(round(price, 2), self.tick)
        return [OrderRequest(side=side, price=price, quantity=quantity)]