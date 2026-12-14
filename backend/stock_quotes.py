"""Starting prices for stock simulations. No market data is fetched during a run."""

from datetime import datetime, timezone
from time import monotonic
from typing import Literal

import httpx
from pydantic import BaseModel, Field

StockSymbol = Literal["AAPL", "MSFT", "NVDA", "TSLA", "AMZN"]


class StockQuote(BaseModel):
    symbol: StockSymbol
    price: float = Field(strict=True, gt=0, allow_inf_nan=False)
    as_of: datetime


class QuoteUnavailable(Exception):
    pass


class StockQuotes:
    def __init__(self):
        self._cache: dict[StockSymbol, tuple[float, StockQuote]] = {}

    async def get(self, symbol: StockSymbol) -> StockQuote:
        cached = self._cache.get(symbol)
        if cached and monotonic() < cached[0]:
            return cached[1]

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
                    params={"range": "1d", "interval": "1d"},
                    headers={"User-Agent": "Mozilla/5.0 (compatible; CS222MarketSimulator/1.0)"},
                )
                response.raise_for_status()
            meta = response.json()["chart"]["result"][0]["meta"]
            if meta["symbol"] != symbol or meta["currency"] != "USD":
                raise ValueError("Unexpected symbol or currency")
            quote = StockQuote(
                symbol=symbol,
                price=meta["regularMarketPrice"],
                as_of=datetime.fromtimestamp(meta["regularMarketTime"], tz=timezone.utc),
            )
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, OverflowError, OSError) as exc:
            raise QuoteUnavailable(symbol) from exc

        self._cache[symbol] = (monotonic() + 60, quote)
        return quote
