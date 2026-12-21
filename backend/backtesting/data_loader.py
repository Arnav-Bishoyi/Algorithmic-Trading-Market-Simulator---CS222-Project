"""Load adjusted daily bars for a single-stock backtest."""

import datetime as dt
from itertools import pairwise
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal, Protocol
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from yfinance.exceptions import YFPricesMissingError

from stock_quotes import StockSymbol


class ProviderUnavailable(RuntimeError):
    """The data source could not complete the request."""


class InsufficientHistory(ValueError):
    """There are too few trading sessions before the requested period."""


class DailyBar(BaseModel):
    """One exchange-local session. Prices already include corporate adjustments."""

    model_config = ConfigDict(frozen=True, strict=True, allow_inf_nan=False)

    date: dt.date
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    volume: int = Field(ge=0)

    @model_validator(mode="after")
    def check_range(self):
        if not (self.low <= self.open <= self.high and self.low <= self.close <= self.high):
            raise ValueError(f"Open and close must be within the daily range on {self.date}")
        return self


class HistoricalDataProvider(Protocol):
    name: str

    def fetch(self, ticker: StockSymbol, start: dt.date | None, end: dt.date) -> list[DailyBar]:
        """Return adjusted bars through end, inclusive. None requests all earlier history."""
        ...


class YFinanceProvider:
    name = "yfinance"

    def fetch(self, ticker: StockSymbol, start: dt.date | None, end: dt.date) -> list[DailyBar]:
        period = {"start": start.isoformat()} if start else {"period": "max"}
        try:
            frame = yf.Ticker(ticker).history(
                **period,
                end=(end + dt.timedelta(days=1)).isoformat(),  # yfinance excludes end
                interval="1d",
                auto_adjust=True,
                actions=False,
                keepna=True,
                # Keep download errors visible without changing process-wide yf.config.
                raise_errors=True,
            )
        except YFPricesMissingError:
            return []
        except Exception as exc:
            # yfinance may propagate HTTP client errors as well as its own exceptions.
            raise ProviderUnavailable(f"Could not load {ticker} history from yfinance") from exc

        if not isinstance(frame, pd.DataFrame):
            raise ValueError(f"Expected a daily price table for {ticker}")
        if len(frame.index) == 0:
            return []
        columns = ["Open", "High", "Low", "Close", "Volume"]
        if not frame.columns.is_unique or not set(columns).issubset(frame.columns):
            raise ValueError(f"Missing or duplicate price or volume columns for {ticker}")
        if not isinstance(frame.index, pd.DatetimeIndex) or frame.index.hasnans:
            raise ValueError(f"Invalid trading dates for {ticker}")
        return [
            DailyBar(
                date=row.Index.date(), open=row.Open, high=row.High,
                low=row.Low, close=row.Close, volume=row.Volume,
            )
            for row in frame[columns].itertuples()
        ]


class HistoryRequest(BaseModel):
    """These settings also identify a cached snapshot."""

    model_config = ConfigDict(frozen=True, strict=True)

    ticker: StockSymbol
    start_date: dt.date
    end_date: dt.date
    warmup_sessions: int = Field(ge=0)
    provider: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    auto_adjust: Literal[True]

    @model_validator(mode="after")
    def check_dates(self):
        if self.start_date > self.end_date:
            raise ValueError("start_date must be on or before end_date")
        if self.end_date == dt.date.max:
            raise ValueError("end_date must allow an exclusive upper bound")
        return self


class HistoricalData(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)

    request: HistoryRequest
    warmup: tuple[DailyBar, ...]
    sessions: tuple[DailyBar, ...]

    @model_validator(mode="after")
    def check_sessions(self):
        request = self.request
        if not self.sessions:
            raise ValueError(f"No trading sessions for {request.ticker} in the requested period")
        if len(self.warmup) != request.warmup_sessions:
            raise ValueError("Wrong number of warm-up sessions")
        if self.warmup and self.warmup[-1].date >= request.start_date:
            raise ValueError("Warm-up sessions must precede the requested period")
        if self.sessions[0].date < request.start_date or self.sessions[-1].date > request.end_date:
            raise ValueError("Trading sessions outside the requested period")
        if any(a.date >= b.date for a, b in pairwise(self.warmup + self.sessions)):
            raise ValueError("Trading dates must be unique and in order")
        return self


class HistoricalDataLoader:
    def __init__(
        self,
        provider: HistoricalDataProvider | None = None,
        cache_dir: Path = Path("data/backtesting"),
    ):
        self.provider = provider or YFinanceProvider()
        self.cache_dir = cache_dir

    def load(
        self,
        ticker: StockSymbol,
        start_date: dt.date,
        end_date: dt.date,
        warmup_sessions: int = 0,
    ) -> HistoricalData:
        """Load an inclusive date range and exactly the requested preceding sessions."""
        request = HistoryRequest(
            ticker=ticker, start_date=start_date, end_date=end_date,
            warmup_sessions=warmup_sessions, provider=self.provider.name, auto_adjust=True,
        )
        # Today's bar can still change. Never freeze it or a partial future range.
        if end_date >= dt.datetime.now(ZoneInfo("America/New_York")).date():
            return self._fetch(request)

        path = self.cache_dir / (
            f"{request.provider}-{ticker}-{start_date}-{end_date}-{warmup_sessions}-adjusted.json"
        )
        try:
            cached = HistoricalData.model_validate_json(path.read_bytes())
            if cached.request == request:
                return cached
        except (FileNotFoundError, ValidationError):
            pass  # Missing or invalid snapshots are replaced after a valid fetch.

        data = self._fetch(request)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        # Readers must never see a partially written JSON file.
        with NamedTemporaryFile(dir=self.cache_dir, delete=False) as temp:
            temp.write(data.model_dump_json().encode())
        Path(temp.name).replace(path)
        return data

    def _fetch(self, request: HistoryRequest) -> HistoricalData:
        start = request.start_date
        count = request.warmup_sessions
        # Allow for weekends and holidays, then widen once if the dates were sparse.
        days = 2 * count + 7 if count else 0
        first = start - dt.timedelta(days=days) if days < start.toordinal() else None
        bars = self.provider.fetch(request.ticker, first, request.end_date)
        if first is not None and sum(bar.date < start for bar in bars) < count:
            bars = self.provider.fetch(request.ticker, None, request.end_date)

        bars = sorted(bars, key=lambda bar: bar.date)
        if any(a.date == b.date for a, b in pairwise(bars)):
            raise ValueError("Duplicate trading date")
        earlier = [bar for bar in bars if bar.date < start]
        sessions = tuple(bar for bar in bars if start <= bar.date <= request.end_date)
        if sessions and len(earlier) < count:
            raise InsufficientHistory(
                f"{request.ticker} needs {count} warm-up sessions before {start}, "
                f"but only {len(earlier)} are available"
            )
        return HistoricalData(
            request=request,
            warmup=tuple(earlier[-count:]) if count else (),
            sessions=sessions,
        )
