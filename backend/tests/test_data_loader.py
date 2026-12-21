import json
from datetime import date, timedelta
from unittest.mock import Mock

import pandas as pd
import pytest
from yfinance.exceptions import YFPricesMissingError

from backtesting.data_loader import (
    DailyBar,
    HistoricalDataLoader,
    InsufficientHistory,
    ProviderUnavailable,
)


FRIDAY = date(2024, 1, 5)
MONDAY = date(2024, 1, 8)


def bar(day):
    return DailyBar(date=day, open=100, high=110, low=95, close=105, volume=250)


class FakeProvider:
    name = "fake"

    def __init__(self, *dates):
        self.dates = dates
        self.calls = []

    def fetch(self, ticker, start, end):
        self.calls.append((ticker, start, end))
        return [bar(day) for day in self.dates if (start is None or day >= start) and day <= end]


def test_inclusive_weekend_range_reuses_disk_cache(tmp_path):
    provider = FakeProvider(MONDAY, FRIDAY)
    result = HistoricalDataLoader(provider, tmp_path).load("AAPL", FRIDAY, MONDAY)
    assert result.sessions == (bar(FRIDAY), bar(MONDAY))
    assert result.warmup == ()
    assert provider.calls == [("AAPL", FRIDAY, MONDAY)]

    snapshot = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert snapshot["request"] == {
        "ticker": "AAPL", "provider": "fake", "auto_adjust": True,
        "start_date": "2024-01-05", "end_date": "2024-01-08", "warmup_sessions": 0,
    }
    offline = FakeProvider()
    assert HistoricalDataLoader(offline, tmp_path).load("AAPL", FRIDAY, MONDAY) == result
    assert not offline.calls


def test_warmup_uses_only_the_last_preceding_sessions(tmp_path):
    thursday = date(2024, 1, 4)
    provider = FakeProvider(FRIDAY, MONDAY, date(2024, 1, 2), thursday)
    result = HistoricalDataLoader(provider, tmp_path).load("MSFT", MONDAY, MONDAY, 2)
    assert result.warmup == (bar(thursday), bar(FRIDAY))
    assert result.sessions == (bar(MONDAY),)
    assert len(provider.calls) == 1


def test_sparse_history_widens_the_search_once(tmp_path):
    before_gap = date(2023, 12, 1)
    provider = FakeProvider(before_gap, MONDAY)
    result = HistoricalDataLoader(provider, tmp_path).load("TSLA", MONDAY, MONDAY, 1)
    assert result.warmup == (bar(before_gap),)
    assert len(provider.calls) == 2
    assert provider.calls[-1] == ("TSLA", None, MONDAY)


def test_insufficient_warmup_is_not_cached(tmp_path):
    loader = HistoricalDataLoader(FakeProvider(MONDAY, FRIDAY), tmp_path)
    with pytest.raises(InsufficientHistory, match="only 1"):
        loader.load("NVDA", MONDAY, MONDAY, 2)
    assert not list(tmp_path.iterdir())


def test_warmup_alone_does_not_make_a_weekend_tradable(tmp_path):
    loader = HistoricalDataLoader(FakeProvider(FRIDAY, MONDAY), tmp_path)
    with pytest.raises(ValueError, match="No trading sessions"):
        loader.load("AAPL", date(2024, 1, 6), date(2024, 1, 7), 1)
    assert not list(tmp_path.iterdir())


def test_duplicate_trading_dates_are_rejected_before_caching(tmp_path):
    loader = HistoricalDataLoader(FakeProvider(FRIDAY, MONDAY, FRIDAY), tmp_path)
    with pytest.raises(ValueError, match="Duplicate"):
        loader.load("AAPL", FRIDAY, MONDAY)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("args", [
    ("AAPL", MONDAY, FRIDAY, 0),
    ("UNKNOWN", FRIDAY, MONDAY, 0),
    ("AAPL", FRIDAY, MONDAY, -1),
    ("AAPL", FRIDAY, MONDAY, 1.5),
])
def test_invalid_request_never_reaches_provider(tmp_path, args):
    provider = FakeProvider()
    with pytest.raises(ValueError):
        HistoricalDataLoader(provider, tmp_path).load(*args)
    assert not provider.calls


@pytest.mark.parametrize("field, value", [
    ("open", 0), ("low", -1), ("close", float("nan")), ("high", float("inf")),
    ("low", 101), ("high", 104), ("volume", -1), ("volume", 1.5),
])
def test_reject_invalid_bars(field, value):
    values = bar(FRIDAY).model_dump()
    values[field] = value
    with pytest.raises(ValueError):
        DailyBar(**values)


def test_cache_separates_symbols_dates_providers_and_warmup_counts(tmp_path):
    provider = FakeProvider(FRIDAY, MONDAY)
    loader = HistoricalDataLoader(provider, tmp_path)
    loader.load("AAPL", FRIDAY, MONDAY)
    loader.load("NVDA", FRIDAY, MONDAY)
    loader.load("AAPL", MONDAY, MONDAY)
    loader.load("AAPL", MONDAY, MONDAY, 1)
    provider.name = "other"
    loader.load("AAPL", FRIDAY, MONDAY)
    assert len(list(tmp_path.glob("*.json"))) == len(provider.calls) == 5


def test_invalid_or_mismatched_cache_is_refetched(tmp_path):
    provider = FakeProvider(FRIDAY, MONDAY)
    loader = HistoricalDataLoader(provider, tmp_path)
    expected = loader.load("AAPL", FRIDAY, MONDAY)
    path = next(tmp_path.glob("*.json"))
    snapshot = json.loads(path.read_text())
    snapshot["request"]["ticker"] = "MSFT"
    path.write_text(json.dumps(snapshot))
    assert loader.load("AAPL", FRIDAY, MONDAY) == expected
    snapshot = json.loads(path.read_text())
    snapshot["sessions"][0]["close"] = -1
    path.write_text(json.dumps(snapshot))
    assert loader.load("AAPL", FRIDAY, MONDAY) == expected
    path.write_text("{")
    assert loader.load("AAPL", FRIDAY, MONDAY) == expected
    assert len(provider.calls) == 4


def test_unfinished_period_is_not_cached(tmp_path):
    provider = FakeProvider(FRIDAY)
    HistoricalDataLoader(provider, tmp_path).load("AAPL", FRIDAY, date.today() + timedelta(days=1))
    assert not list(tmp_path.iterdir())


@pytest.fixture
def ticker(monkeypatch):
    factory = Mock()
    monkeypatch.setattr("backtesting.data_loader.yf.Ticker", factory)
    factory.return_value.history.return_value = pd.DataFrame(
        {"Open": [100.0], "High": [110.0], "Low": [95.0], "Close": [105.0],
         "Volume": [250], "Dividends": [2.0]},
        index=pd.DatetimeIndex(["2024-01-08"], tz="America/New_York"),
    )
    return factory


def test_yfinance_requests_adjusted_prices_and_includes_the_final_date(tmp_path, ticker):
    result = HistoricalDataLoader(cache_dir=tmp_path).load("AMZN", MONDAY, MONDAY)
    assert result.sessions == (bar(MONDAY),)
    ticker.assert_called_once_with("AMZN")
    ticker.return_value.history.assert_called_once_with(
        start="2024-01-08", end="2024-01-09", interval="1d",
        auto_adjust=True, actions=False, keepna=True, raise_errors=True,
    )


def test_missing_volume_is_not_cached(tmp_path, ticker):
    del ticker.return_value.history.return_value["Volume"]
    with pytest.raises(ValueError, match="volume columns"):
        HistoricalDataLoader(cache_dir=tmp_path).load("AAPL", MONDAY, MONDAY)
    assert not list(tmp_path.iterdir())


def test_missing_trading_date_is_not_cached(tmp_path, ticker):
    ticker.return_value.history.return_value.index = pd.DatetimeIndex([pd.NaT])
    with pytest.raises(ValueError, match="Invalid trading dates"):
        HistoricalDataLoader(cache_dir=tmp_path).load("MSFT", MONDAY, MONDAY)
    assert not list(tmp_path.iterdir())


def test_yfinance_missing_prices_reports_an_empty_period(tmp_path, ticker):
    ticker.return_value.history.side_effect = YFPricesMissingError("AAPL", "no prices")
    with pytest.raises(ValueError, match="No trading sessions"):
        HistoricalDataLoader(cache_dir=tmp_path).load("AAPL", MONDAY, MONDAY)
    assert not list(tmp_path.iterdir())


def test_provider_timeout_can_be_retried_without_poisoning_cache(tmp_path, ticker):
    loader = HistoricalDataLoader(cache_dir=tmp_path)
    ticker.return_value.history.side_effect = TimeoutError()
    with pytest.raises(ProviderUnavailable, match="AAPL"):
        loader.load("AAPL", FRIDAY, MONDAY)
    assert not list(tmp_path.iterdir())
    ticker.return_value.history.side_effect = None
    assert loader.load("AAPL", FRIDAY, MONDAY).sessions == (bar(MONDAY),)
