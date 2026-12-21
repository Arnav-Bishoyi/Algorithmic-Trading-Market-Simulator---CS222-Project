# Backtesting engine implementation plan

**Status** — Phase 1 is implemented. This plan builds on the [initial design](backtesting-design.md) and [historical data research](data-sources.md).

## Goal

Let a user choose a stock, dates, starting cash, commission, and a trading rule, then see how their portfolio would have performed against buying and holding the same stock. The dashboard should show when the strategy traded, how much it paid in fees, and how far the portfolio fell from its peak.

The simulator currently uses a stock quote to set the starting price. Its agents then determine prices by submitting orders. Backtesting adds a separate mode that replays recorded daily prices. The user's trades change their portfolio while the historical prices stay fixed.

## First release

| Decision | Proposed behavior |
| --- | --- |
| Market data | One of the five stocks already in the dashboard, using adjusted daily prices and inclusive start and end dates |
| Strategies | Buy and hold, moving average crossover, and momentum |
| Portfolio | USD cash and whole shares, with no borrowing or short selling |
| Execution | A decision made after a close can trade at the next available session's open. Charge a flat commission per filled order. |
| Results | Strategy and benchmark equity curves, trade history, total return, maximum drawdown, annualized Sharpe ratio, trade count, and fees |

Daily prices cannot tell us the order queue or the exact price a large trade would receive. The first release assumes full execution at the recorded open with no slippage or market impact. Display these assumptions alongside the results.

## Implementation phases

### 1. Load and validate historical data

- [x] Add a historical data provider in [data_loader.py](../backend/backtesting/data_loader.py). Declare `yfinance` in `backend/requirements.txt` and keep the existing starting quote service independent.
- [x] Normalize each session to a date, adjusted open, high, low, close, and volume. Use consistent adjustments for all prices and avoid crediting dividends a second time.
- [x] Fetch enough earlier sessions to calculate the first signal. Return them separately in `history.warmup` so returns and charts can use only `history.sessions`.
- [x] Sort by trading date. Reject duplicate dates, invalid prices, empty periods, and insufficient history. Skip market closures without inventing prices.
- [x] Cache validated data locally under the ignored `data/backtesting/` directory. Record the ticker, covered dates, provider, and adjustment settings so a run can reuse the same data.

**Acceptance check** — The [offline tests](../backend/tests/test_data_loader.py) verify that unordered sessions spanning a weekend are returned in order, duplicate dates are rejected, and a second identical request uses the cache. See the [usage example](../README.md#load-historical-prices).

### 2. Define a reusable strategy interface

- [ ] In `backend/strategies/base.py`, define a strategy that receives closing prices through the decision date and returns a target of either invested or in cash. Each strategy declares how much history it needs.
- [ ] Implement the following rules in `backend/strategies/` and validate their parameters.

| Strategy | Rule |
| --- | --- |
| Buy and hold | Buy at the first in-range open and hold through the end. Use this rule as the benchmark. |
| Moving average crossover | Invest when the short average exceeds the long average. Otherwise hold cash. Require `0 < short_window < long_window`. |
| Momentum | Invest when the return over a positive lookback exceeds the configured threshold. Otherwise hold cash. |

Keep order sizing and execution outside the strategy. A future adapter in `backend/simulation/agents.py` can turn the same target into order requests for the simulated order book. The current agents can keep their existing behavior.

**Acceptance check** — Test rising, falling, and flat prices. Changing a future price must leave every earlier decision unchanged.

### 3. Replay sessions and account for trades

- [ ] Implement the replay loop in `backend/backtesting/engine.py`, fill rules in `execution.py`, and cash and share accounting in `portfolio.py`.
- [ ] Run the strategy and benchmark with independent portfolios, identical starting cash, trading dates, prices, and commission rules.
- [ ] Use the last warm-up close for the first strategy decision. Buy and hold needs no price history to place its initial order.

For each trading session, perform these steps in order.

1. **At the open**, execute the pending decision. To enter, buy the largest whole number of shares affordable after commission. To exit, sell all shares. Skip unchanged positions and unaffordable orders without charging a fee.
2. **After execution**, record the decision date, fill date, side, quantity, price, and fee. Update cash and shares.
3. **At the close**, record portfolio value as `cash + shares × closing price`.
4. **After the close**, pass the available price history to the strategy and queue its target for the next session.

Value any remaining shares at the final close. Discard decisions with no remaining session to execute them. Do not add a forced sale or an extra commission.

**Acceptance check** — Use this synthetic example as an automated test. Start with $1,000 and a $1 commission. The strategy enters after Thursday's close and exits after Friday's close.

| Session | Open | Close | Fill at open | Cash after fill | Shares | Closing value |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| Friday | $100 | $105 | Buy 9 | $99 | 9 | $1,044 |
| Monday | $102 | $101 | Sell 9 | $1,016 | 0 | $1,016 |

The run should report two trades, $2 in fees, and a 1.6% total return. Friday's exit decision must use Monday's opening price.

### 4. Measure and compare performance

- [ ] In `backend/backtesting/metrics.py`, calculate the same metrics for both portfolios. Include starting cash as the initial value before the first session.

| Metric | Calculation |
| --- | --- |
| Total return | Final portfolio value divided by starting cash, minus one |
| Maximum drawdown | Lowest value of `portfolio value / highest value so far - 1` |
| Annualized Sharpe ratio | Mean daily return divided by its sample standard deviation, multiplied by `√252`. Assume a zero risk-free rate. Return `null` for fewer than two returns or zero volatility. |
| Trades and fees | Count filled orders and sum their commissions |

- [ ] Return dates and values for both equity curves, plus the strategy's trade history. Keep returns as decimal fractions until the dashboard formats them.

**Acceptance check** — Selecting buy and hold produces identical strategy and benchmark results. A strategy that stays in cash has zero return, zero drawdown, no fees, and an undefined Sharpe ratio.

### 5. Connect FastAPI and the React dashboard

- [ ] Register a backtesting router in `backend/api_prototype.py`. Start with a synchronous `POST /backtests` endpoint. Keep each run independent of the active simulation and manual order book.
- [ ] Validate request fields with Pydantic. Distinguish invalid inputs or insufficient history from temporary provider failures.
- [ ] Add a Vite proxy for `/api/backtests` in `frontend/vite.config.ts` using the existing backend target and path rewrite.
- [ ] Add a Backtesting view under `frontend/src/` with a configuration form, loading and error states, a Recharts comparison chart, a metrics table, and a trade log. Label the trading period, fees, and execution assumptions.

Example request for `POST /backtests`

```json
{
  "ticker": "AAPL",
  "start_date": "2021-01-01",
  "end_date": "2025-12-31",
  "strategy": "moving_average_crossover",
  "params": { "short_window": 20, "long_window": 50 },
  "starting_cash": 10000,
  "commission": 1
}
```

The response should contain `metrics`, `benchmark`, `equity_curve`, `benchmark_equity_curve`, and `trades`. Each curve point has a `date` and `value`. Each trade includes the decision and fill details from phase 3.

**Acceptance check** — Submit the example through the dashboard using fixture data. Verify that both curves share the same dates, the final values match the reported returns, and running a backtest leaves a paused simulation unchanged.

## Release checklist

- [ ] Add offline tests in `backend/tests/` for data loading, strategy decisions, fills, accounting, metrics, and API errors. Verify repeatability with identical inputs and cached data.
- [ ] Run `python -m pytest backend`, `npm --prefix frontend run lint`, and `npm --prefix frontend run build` from the repository root.
- [ ] Start the app with `docker compose up --build`. Check a historical run, a failed data request, and the existing simulation controls.
- [ ] Document the API, cache location, assumptions, and a sample run in the [README](../README.md). Explain that a historical result does not predict future returns.

## After the first release

Connect the shared strategies to the simulated exchange through an agent adapter. Compare how the same decision rule behaves under different trader mixes and liquidity conditions. Keep simulation steps distinct from trading days when reporting performance.

Then consider configurable slippage, tests on dates held out during strategy development, and comparisons across multiple strategies. Add background jobs if measured request times make interactive runs too slow.
