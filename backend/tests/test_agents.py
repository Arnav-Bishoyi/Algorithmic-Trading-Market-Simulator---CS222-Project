import numpy as np

from simulation.agents import MarketMaker, MomentumTrader, NoiseTrader, ValueTrader
from simulation.order import Order, Side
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


# ----- Market maker -----

def test_market_maker_quotes_both_sides_around_reference():
    mm = MarketMaker(trader_id=1, half_spread=0.1, quantity=5)
    bid, ask = mm.decide(0, OrderBook(), 100.0, np.random.default_rng(0))
    assert bid.side == Side.BUY and ask.side == Side.SELL
    assert bid.price == 99.9 and ask.price == 100.1
    assert bid.quantity == ask.quantity == 5


def test_market_maker_shifts_quotes_down_when_long():
    mm = MarketMaker(trader_id=1, half_spread=0.1, skew=0.01)
    rng = np.random.default_rng(0)
    flat = mm.decide(0, OrderBook(), 100.0, rng, inventory=0)
    long = mm.decide(0, OrderBook(), 100.0, rng, inventory=20)
    assert long[0].price < flat[0].price
    assert long[1].price < flat[1].price


def test_market_maker_shifts_quotes_up_when_short():
    mm = MarketMaker(trader_id=1, half_spread=0.1, skew=0.01)
    rng = np.random.default_rng(0)
    flat = mm.decide(0, OrderBook(), 100.0, rng, inventory=0)
    short = mm.decide(0, OrderBook(), 100.0, rng, inventory=-20)
    assert short[0].price > flat[0].price


def test_market_maker_ask_always_above_bid():
    mm = MarketMaker(trader_id=1, half_spread=0.0)
    bid, ask = mm.decide(0, OrderBook(), 100.0, np.random.default_rng(0))
    assert ask.price > bid.price


def test_market_maker_cancels_only_its_own_orders():
    book = OrderBook()
    book.add_order(Order(1, trader_id=1, side=Side.BUY, price=99.0, quantity=5, timestamp=0))
    book.add_order(Order(2, trader_id=2, side=Side.BUY, price=98.0, quantity=5, timestamp=0))
    mm = MarketMaker(trader_id=1)
    assert mm.cancels(book) == [1]


# ----- Momentum trader -----

def momentum_decide(history, **kwargs):
    trader = MomentumTrader(trader_id=1, lookback=3, threshold=0.01, **kwargs)
    return trader.decide(0, OrderBook(), 100.0, np.random.default_rng(0),
                         price_history=history)


def test_momentum_trader_buys_after_a_rise():
    orders = momentum_decide([100, 101, 102, 103])  # +3% over 3 steps
    assert len(orders) == 1
    assert orders[0].side == Side.BUY
    assert orders[0].price > 100.0  # priced through the reference so it fills


def test_momentum_trader_sells_after_a_fall():
    orders = momentum_decide([103, 102, 101, 100])
    assert len(orders) == 1
    assert orders[0].side == Side.SELL
    assert orders[0].price < 100.0


def test_momentum_trader_does_nothing_when_price_is_flat():
    assert momentum_decide([100, 100.1, 100, 100.1]) == []


def test_momentum_trader_waits_for_enough_history():
    assert momentum_decide([100, 105]) == []


# ----- Value trader -----

def value_decide(reference_price, seed=0, **kwargs):
    trader = ValueTrader(trader_id=1, fair_value=100.0, threshold=0.01, **kwargs)
    return trader.decide(0, OrderBook(), reference_price, np.random.default_rng(seed))


def test_value_trader_buys_when_price_is_below_fair_value():
    orders = value_decide(95.0)
    assert len(orders) == 1
    assert orders[0].side == Side.BUY
    assert orders[0].price > 95.0  # priced through the reference so it fills


def test_value_trader_sells_when_price_is_above_fair_value():
    orders = value_decide(105.0)
    assert len(orders) == 1
    assert orders[0].side == Side.SELL
    assert orders[0].price < 105.0


def test_value_trader_does_nothing_near_fair_value():
    assert value_decide(100.5) == []  # only 0.5% away, inside the 1% threshold


def test_value_trader_trades_bigger_when_price_is_further_from_fair_value():
    small = value_decide(98.0, seed=3)[0].quantity   # 2% below fair value
    large = value_decide(90.0, seed=3)[0].quantity   # 10% below fair value
    assert large > small