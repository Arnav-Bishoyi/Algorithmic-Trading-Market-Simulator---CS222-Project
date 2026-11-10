from simulation.order import Order, Side
from simulation.order_book import OrderBook


def make_order(order_id, side, price, quantity, timestamp = 0):
    return Order(order_id = order_id, trader_id = 1, side = side,
                 price = price, quantity = quantity, timestamp = timestamp)


def test_non_crossing_orders_rest_in_book():
    book = OrderBook()
    assert book.add_order(make_order(1, Side.BUY, 99.0, 10)) == []
    assert book.add_order(make_order(2, Side.SELL, 101.0, 10)) == []
    assert book.best_bid() == 99.0
    assert book.best_ask() == 101.0
    assert book.spread() == 2.0
    assert book.mid_price() == 100.0


def test_full_fill():
    book = OrderBook()
    book.add_order(make_order(1, Side.SELL, 100.0, 10))
    trades = book.add_order(make_order(2, Side.BUY, 100.0, 10))
    assert len(trades) == 1
    assert trades[0].price == 100.0
    assert trades[0].quantity == 10
    assert book.best_bid() is None
    assert book.best_ask() is None


def test_partial_fill_rests_remainder():
    book = OrderBook()
    book.add_order(make_order(1, Side.SELL, 100.0, 5))
    trades = book.add_order(make_order(2, Side.BUY, 100.0, 8))
    assert trades[0].quantity == 5
    assert book.best_ask() is None
    assert book.best_bid() == 100.0
    assert book.orders[2].quantity == 3


def test_trade_executes_at_resting_price():
    book = OrderBook()
    book.add_order(make_order(1, Side.SELL, 100.0, 10))
    trades = book.add_order(make_order(2, Side.BUY, 105.0, 10))
    assert trades[0].price == 100.0


def test_time_priority_at_same_price():
    book = OrderBook()
    book.add_order(make_order(1, Side.SELL, 100.0, 5, timestamp=0))
    book.add_order(make_order(2, Side.SELL, 100.0, 5, timestamp=1))
    trades = book.add_order(make_order(3, Side.BUY, 100.0, 5, timestamp=2))
    assert trades[0].sell_order_id == 1  # earliest order fills first


def test_price_priority():
    book = OrderBook()
    book.add_order(make_order(1, Side.SELL, 101.0, 5))
    book.add_order(make_order(2, Side.SELL, 100.0, 5))
    trades = book.add_order(make_order(3, Side.BUY, 101.0, 5))
    assert trades[0].sell_order_id == 2  # cheaper ask fills first


def test_cancel_order():
    book = OrderBook()
    book.add_order(make_order(1, Side.BUY, 99.0, 10))
    assert book.cancel_order(1) is True
    assert book.best_bid() is None
    assert book.cancel_order(1) is False  # already gone


def test_order_sweeps_multiple_price_levels():
    book = OrderBook()
    book.add_order(make_order(1, Side.SELL, 100.0, 5))
    book.add_order(make_order(2, Side.SELL, 101.0, 5))
    trades = book.add_order(make_order(3, Side.BUY, 101.0, 8))
    assert [(t.price, t.quantity) for t in trades] == [(100.0, 5), (101.0, 3)]
    assert book.best_ask() == 101.0
    assert book.orders[2].quantity == 2
    assert book.best_bid() is None


def test_cancel_keeps_other_orders_at_same_price():
    book = OrderBook()
    book.add_order(make_order(1, Side.BUY, 99.0, 5))
    book.add_order(make_order(2, Side.BUY, 99.0, 5))
    assert book.cancel_order(1) is True
    assert book.best_bid() == 99.0  # level still exists
    assert 1 not in book.orders and 2 in book.orders
    trades = book.add_order(make_order(3, Side.SELL, 99.0, 5))
    assert trades[0].buy_order_id == 2


def test_incoming_sell_hits_best_bid_first():
    book = OrderBook()
    book.add_order(make_order(1, Side.BUY, 100.0, 5))
    book.add_order(make_order(2, Side.BUY, 99.0, 5))
    trades = book.add_order(make_order(3, Side.SELL, 99.0, 5))
    assert trades[0].buy_order_id == 1
    assert trades[0].price == 100.0  # resting bid's price, not the seller's