import numpy as np

from simulation.agents import NoiseTrader
from simulation.order_book import OrderBook


def test_never_trades_when_probability_is_zero():
    trader = NoiseTrader(trader_id=1, trade_prob=0.0)
    rng = np.random.default_rng(0)
    assert trader.decide(0, OrderBook(), 100.0, rng) == []


def test_always_trades_when_probability_is_one():
    trader = NoiseTrader(trader_id=1, trade_prob=1.0, max_quantity=10)
    rng = np.random.default_rng(0)
    for step in range(100):
        orders = trader.decide(step, OrderBook(), 100.0, rng)
        assert len(orders) == 1
        assert 1 <= orders[0].quantity <= 10
        assert orders[0].price > 0


def test_same_seed_gives_same_orders():
    trader = NoiseTrader(trader_id=1, trade_prob=1.0)
    rng_a = np.random.default_rng(42)
    rng_b = np.random.default_rng(42)
    orders_a = [trader.decide(s, OrderBook(), 100.0, rng_a) for s in range(20)]
    orders_b = [trader.decide(s, OrderBook(), 100.0, rng_b) for s in range(20)]
    assert orders_a == orders_b


