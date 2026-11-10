from collections import deque
from typing import Dict, List, Optional

from sortedcontainers import SortedDict

from simulation.order import Order, Side, Trade


# Holds the current state of the market in this instant (which orders are waiting to trade at what price in what order)
class OrderBook:
    """
    A limit order book that matches orders by price-time priority.

    The book stores only the current state of the market: the orders that
    are waiting to trade. Trades are returned to the caller, not stored.

    Example (shorthand: #id SIDE quantity @ price):

        bids = {
            99:  deque([#2 BUY 5 @ 99]),
            100: deque([#1 BUY 10 @ 100, #5 BUY 4 @ 100]),
        }
        asks = {
            101: deque([#3 SELL 10 @ 101, #6 SELL 7 @ 101]),
            102: deque([#4 SELL 5 @ 102]),
        }

    - Prices are kept sorted. Best bid = highest bid price (100),
      best ask = lowest ask price (101).
    - Orders at the same price wait in a line, oldest first:
      #1 arrived before #5, so #1 fills first at price 100.
    """

    def __init__(self) -> None:
        # Enforces price-time priority
        self.bids = SortedDict()  # price -> deque of resting buy orders
        self.asks = SortedDict()  # price -> deque of resting sell orders

        self.orders: Dict[int, Order] = {}  # maps order_id to its order for fast lookup

    def best_bid(self) -> Optional[float]:
        if not self.bids:
            return None
        return self.bids.peekitem(-1)[0]  # index -1 gives highest bid price

    def best_ask(self) -> Optional[float]:
        if not self.asks:
            return None
        return self.asks.peekitem(0)[0]  # index 0 gives lowest ask price

    def spread(self) -> Optional[float]:
        bid, ask = self.best_bid(), self.best_ask()
        if bid is None or ask is None:
            return None
        return ask - bid

    def mid_price(self) -> Optional[float]:
        bid, ask = self.best_bid(), self.best_ask()
        if bid is None or ask is None:
            return None
        return (bid + ask) / 2


    def add_order(self, order: Order) -> List[Trade]: # Add an order to the book, matching it if possible
        trades = self._match(order)
        if order.quantity > 0:
            self._rest(order)
        return trades # Returning trades to the caller but not storing them in the book

    def cancel_order(self, order_id: int) -> bool: # Remove a resting order from the book
        order = self.orders.pop(order_id, None)
        if order is None: # No order found in the book
            return False
        book = self.bids if order.side == Side.BUY else self.asks
        level = book[order.price]
        level.remove(order)
        if not level: # No remaining orders at this price level
            del book[order.price]
        return True


    def _crosses(self, order: Order, best_price: float) -> bool: # Check if the incoming order would trade at the best resting price
        if order.side == Side.BUY:
            return best_price <= order.price # Buy would trade if greater than or equal to best ask price
        return best_price >= order.price # Sell would trade if less than or equal to best bid price

    def _match(self, order: Order) -> List[Trade]:
        trades = []
        book = self.asks if order.side == Side.BUY else self.bids # Opposite side book for matching

        while order.quantity > 0 and book:
            best_price = book.peekitem(0)[0] if order.side == Side.BUY else book.peekitem(-1)[0] # best ask for buy orders, best bid for sell orders
            if not self._crosses(order, best_price):
                break

            level = book[best_price]
            resting = level[0]  # earliest order at the best price (time priority)
            quantity = min(order.quantity, resting.quantity)

            if order.side == Side.BUY:
                buy_id, sell_id = order.order_id, resting.order_id
            else:
                buy_id, sell_id = resting.order_id, order.order_id

            trades.append(Trade(
                buy_order_id = buy_id,
                sell_order_id = sell_id,
                price = best_price,  # trades happen at the resting order's price
                quantity = quantity,
                timestamp = order.timestamp,
            ))

            order.quantity -= quantity
            resting.quantity -= quantity

            if resting.quantity == 0:
                level.popleft()
                del self.orders[resting.order_id]
                if not level:
                    del book[best_price]

        return trades

    def _rest(self, order: Order) -> None: # Add an order to the book as a resting order
        book = self.bids if order.side == Side.BUY else self.asks
        book.setdefault(order.price, deque()).append(order)
        self.orders[order.order_id] = order