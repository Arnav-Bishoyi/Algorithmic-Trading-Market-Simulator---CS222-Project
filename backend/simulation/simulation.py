from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Tuple

import numpy as np

from simulation.agents import Agent, MarketMaker, MomentumTrader, NoiseTrader, ValueTrader
from simulation.order import Order, Trade
from simulation.order_book import OrderBook


@dataclass
class SimulationConfig:
    num_steps: int = 200
    seed: int = 0
    initial_price: float = 100.0
    num_noise_traders: int = 20
    num_market_makers: int = 0
    num_momentum_traders: int = 0
    num_value_traders: int = 0
    anchor_strength: float = 0.05  # 0 = follow the market fully; higher = pulled toward initial_price
    order_ttl: int = 20  # resting orders older than this many steps are cancelled


@dataclass
class StepStats:
    """A snapshot of the market at the end of one step."""
    step: int
    price: float # last trade price
    best_bid: Optional[float]
    best_ask: Optional[float]
    spread: Optional[float]
    volume: int # shares traded during this step
    bid_depth: int # total shares waiting on the buy side
    ask_depth: int # total shares waiting on the sell side


@dataclass
class Ledger:
    """One trader's money and shares. Starts at zero; can go negative."""
    cash: float = 0.0 # how much money the trader gained/lost from trading
    inventory: int = 0 # how many shares the trader currently owns (negative means shorting)


@dataclass
class SimulationResult:
    history: List[StepStats]
    trades: List[Trade]
    ledgers: Dict[int, Ledger]


class Simulation:
    def __init__(self, config: SimulationConfig,
                 agents: Optional[List[Agent]] = None) -> None:
        self.config = config
        self.rng = np.random.default_rng(config.seed) # the one shared random generator
        self.book = OrderBook()
        self.agents = agents if agents is not None else self._build_agents() # list of every simulated trader
        self.ledgers: Dict[int, Ledger] = {a.trader_id: Ledger() for a in self.agents} # maps trader_id to their ledger (cash and inventory)
        self.order_owner: Dict[int, int] = {} # order_id -> trader_id
        self.expiry_queue: Deque[Tuple[int, int]] = deque()  # (expire_step, order_id)
        self.next_order_id = 1
        self.last_price = config.initial_price
        self.price_history: List[float] = [config.initial_price]  # one price per step
        self.trades: List[Trade] = []
        self.history: List[StepStats] = []

    def _build_agents(self) -> List[Agent]:
        agents: List[Agent] = []
        next_id = 0
        for _ in range(self.config.num_noise_traders):
            agents.append(NoiseTrader(trader_id=next_id))
            next_id += 1
        for _ in range(self.config.num_market_makers):
            agents.append(MarketMaker(trader_id=next_id))
            next_id += 1
        for _ in range(self.config.num_momentum_traders):
            agents.append(MomentumTrader(trader_id=next_id))
            next_id += 1
        for _ in range(self.config.num_value_traders):
            agents.append(ValueTrader(trader_id=next_id,
                              fair_value=self.config.initial_price))
            next_id += 1
        return agents

    def run(self) -> SimulationResult:
        while self.step():
            pass
        return self.result()

    def step(self) -> bool:
        """Advance one step and return whether the simulation advanced."""
        step = len(self.history)
        if step >= self.config.num_steps:
            return False
        self._step(step)
        return True

    def result(self) -> SimulationResult:
        return SimulationResult(self.history, self.trades, self.ledgers)

    def _reference_price(self) -> float:
        mid = self.book.mid_price()
        market = mid if mid is not None else self.last_price
        a = self.config.anchor_strength
        return (1 - a) * market + a * self.config.initial_price

    def _expire_old_orders(self, step: int) -> None:
        """Cancel resting orders whose lifetime is over (no-op if already filled)."""
        while self.expiry_queue and self.expiry_queue[0][0] <= step:
            _, order_id = self.expiry_queue.popleft()
            self.book.cancel_order(order_id)

    def _step(self, step: int) -> None:
        self._expire_old_orders(step)
        reference = self._reference_price()
        volume = 0

        for idx in self.rng.permutation(len(self.agents)):
            agent = self.agents[idx]

            for order_id in agent.cancels(self.book):
                self.book.cancel_order(order_id)

            requests = agent.decide(step, self.book, reference, self.rng,
                                    inventory=self.ledgers[agent.trader_id].inventory,
                                    price_history=self.price_history)

            for req in requests:
                order = Order(
                    order_id=self.next_order_id,
                    trader_id=agent.trader_id,
                    side=req.side,
                    price=req.price,
                    quantity=req.quantity,
                    timestamp=step,
                )
                self.next_order_id += 1
                self.order_owner[order.order_id] = agent.trader_id
                self.expiry_queue.append((step + self.config.order_ttl, order.order_id))

                for trade in self.book.add_order(order):
                    self._record_trade(trade)
                    volume += trade.quantity

        self.price_history.append(self.last_price)
        self.history.append(StepStats(
            step=step,
            price=self.last_price,
            best_bid=self.book.best_bid(),
            best_ask=self.book.best_ask(),
            spread=self.book.spread(),
            volume=volume,
            bid_depth=self._depth(self.book.bids),
            ask_depth=self._depth(self.book.asks),
        ))

    def _record_trade(self, trade: Trade) -> None:
        buyer = self.ledgers[self.order_owner[trade.buy_order_id]]
        seller = self.ledgers[self.order_owner[trade.sell_order_id]]
        value = trade.price * trade.quantity
        buyer.cash -= value
        buyer.inventory += trade.quantity
        seller.cash += value
        seller.inventory -= trade.quantity
        self.last_price = trade.price
        self.trades.append(trade)

    @staticmethod
    def _depth(side) -> int: # side is book.bids or book.asks (returns total quantity of shares waiting on that side)
        return sum(order.quantity for level in side.values() for order in level)
