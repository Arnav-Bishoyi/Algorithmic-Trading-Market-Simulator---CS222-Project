from simulation.order import Order, Side


def test_order_creation():
    order = Order(order_id = 1, trader_id = 7, side = Side.BUY, price = 100.0, quantity = 10, timestamp = 0)
    assert order.side == Side.BUY
    assert order.quantity == 10