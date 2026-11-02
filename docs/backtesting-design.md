# Backtesting Engine: Initial Design

Owner: Ashwin Priyadarshi (ashwinp4)
Status: Draft, for team discussion
Code location: `backend/backtesting/`

## Purpose

The backtesting engine runs a trading strategy on real historical daily stock data and reports how it would have performed. It is the "historical" half of our project; the market simulation engine is the "synthetic" half. Both should use the same strategy code so a user can compare one strategy across both modes.

## Inputs

A backtest request contains:

| Field | Example | Notes |
|---|---|---|
| `ticker` | `"AAPL"` | One stock per run |
| `start_date`, `end_date` | `"2021-01-01"`, `"2025-12-31"` | Daily bars |
| `strategy` | `"moving_average_crossover"` | Name from the shared strategy library |
| `params` | `{"short_window": 20, "long_window": 50}` | Strategy-specific |
| `starting_cash` | `10000` | |
| `commission` | `1.00` | Flat fee per trade |

## How it works

1. **Load data.** Fetch daily OHLCV data with yfinance and cache it locally in `data/` (already in `.gitignore`, so downloaded Yahoo data is never committed). Use adjusted prices so stock splits do not look like crashes (see `docs/data-sources.md`).
2. **Run the strategy day by day.** On each day, the strategy sees only data up to that day and returns a target position (for example, "hold 10 shares" or "hold 0 shares").
3. **Fill orders on the next day's open.** If the target position changes, the trade executes at the next day's opening price, plus commission. This avoids using information the strategy could not have known.
4. **Track the portfolio.** Record cash, shares held, and total value each day.
5. **Compute metrics.** Total return, maximum drawdown, Sharpe ratio (annualized, 252 trading days, risk-free rate 0), number of trades, and the same metrics for buy-and-hold as a benchmark.

## Output

A JSON-friendly result that the FastAPI backend can return and the React frontend can chart:

```json
{
  "metrics": {"total_return": 0.18, "max_drawdown": -0.12, "sharpe": 0.9, "num_trades": 14},
  "benchmark": {"total_return": 0.25, "max_drawdown": -0.20, "sharpe": 0.8},
  "equity_curve": [{"date": "2021-01-04", "value": 10000.0}],
  "trades": [{"date": "2021-02-10", "side": "buy", "price": 135.2, "quantity": 10}]
}
```

## Planned files

- `backend/backtesting/data_loader.py`: fetch, cache, and clean historical data
- `backend/backtesting/engine.py`: the day-by-day backtest loop
- `backend/backtesting/metrics.py`: return, drawdown, and Sharpe calculations
- `backend/strategies/`: strategies shared with the simulation engine
- `backend/tests/test_backtesting.py`: tests using small fake datasets, never live downloads

## How it connects to the rest of the project

- **API (Arnav):** the engine needs an endpoint such as `POST /backtests` that accepts the request above and returns the result. The request/response format should be agreed as part of the API contract.
- **Frontend (Aaron):** the frontend needs `equity_curve` and `trades` in a format its charting library can use.
- **Market simulation (Raju):** strategies should share one interface so the same strategy can run in both engines.

## Open questions for the team

1. What is the exact strategy interface (inputs and return value) shared with the simulation engine?
2. Should a backtest run synchronously in the API request, or as a background job if it is slow?
3. Which charting library will the React frontend use, and what data format does it expect?
4. Does the backend need its own Docker service in `docker-compose.yml` (currently only the frontend has one)?
