# Algorithmic-Trading-Market-Simulator---CS222-Project

# Interactive Stock Exchange and Algorithmic Trading Simulator

## Team Members
- Arnav Bishoyi, netid: bishoyi2
- Aaron Varghese
- Ashwin Priyadarshi
- Raju Arisetty


## Running the project

### Start with Docker Compose

With Docker Desktop running, open a terminal in the repository root and run

```sh
docker compose up --build
```

Open [localhost:5173](http://localhost:5173). Once the dashboard shows **API connected**, select **Start simulation** to try the default run with 33 traders and 200 steps.

- **Stop the app** with `Ctrl+C` or run `docker compose down` from the repository root.
- **Restart** with `docker compose up`. Changes in `frontend/src/` appear automatically while the app runs. Use `--build` again after changing backend code or dependencies.

### Run locally without Docker

Use two terminals in the repository root. The Docker images use Python 3.13 and Node.js 22.

**Terminal 1** — Install the backend dependencies and start FastAPI.

```sh
python -m pip install -r backend/requirements.txt
python -m uvicorn api_prototype:app --app-dir backend
```

**Terminal 2** — Install the frontend dependencies and start Vite.

```sh
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open [the dashboard](http://localhost:5173). Vite forwards simulation requests to `http://127.0.0.1:8000` by default. Set `SIMULATION_API_TARGET` before starting Vite if the backend uses a different address.

## Project overview

This simulator lets you explore how different trading strategies interact on a simulated stock exchange. Noise traders, market makers, momentum traders, and value traders submit orders to a shared limit order book. The exchange matches orders at the best available price and fills older orders first when prices are equal.

Use the dashboard to change the mix of traders and see how prices, trading volume, and the bid–ask spread evolve. For example, repeat a run with the same random seed and replace a few noise traders with market makers. Compare the spread and the number of shares available to buy or sell across the two runs.

![Market Simulator dashboard showing Apple (AAPL) price, volume, and order book depth over 1,000 simulated steps](docs/images/dashboard.png)

*This is the first version of the dashboard, with more improvements to come.*

## Running a simulation

Under **Starting price**, keep **Fixed · $100.00** for an offline run or choose Apple (AAPL), Microsoft (MSFT), NVIDIA (NVDA), Tesla (TSLA), or Amazon (AMZN).

For a stock, the backend requests the latest regular-session USD quote from Yahoo Finance when you start the run. Quotes may be delayed and can come from the previous trading session. The dashboard shows the ticker, starting price, and quote time. After that, simulated traders determine every price. Pausing and resuming keeps the same starting quote.

Stock lookups require internet access and no API key. The backend caches each quote for 60 seconds. If a lookup fails, your previous run stays available. Retry or choose the fixed price.

Choose **1–1,000 steps** and **1–100 traders** across all four types. The dashboard starts with a random seed of `42`. To reproduce a run, use the same seed, starting price, and trader settings.

| Trader type | Default count | Behavior |
| --- | ---: | --- |
| Noise traders | 20 | Randomly buy, sell, or sit out a step. |
| Market makers | 3 | Replace their buy and sell quotes each step, adjusting prices based on inventory. |
| Momentum traders | 5 | Buy after a price rise or sell after a drop if the move exceeds a threshold. |
| Value traders | 5 | Buy below their estimate of fair value and sell above it when the gap is large enough. |

Use **Pause** and **Resume** to inspect a run. **Start new run** replaces the current results, even when paused. The backend keeps results in memory, so restarting it also clears them.

### What is a step?

A step is one round in which every trader gets a turn. The simulator removes expired orders, calculates a reference price, and shuffles the traders. As each trader acts, the order book matches compatible orders and updates the buyer's and seller's balances.

A step can produce zero, one, or many trades. Each step adds one point to the price chart. If no trade occurs, the price carries forward and volume is zero. A 200-step run covers steps `0` through `199`.

The API waits 50 milliseconds before each step. A default run takes at least 10 seconds, plus processing time. Steps have no fixed equivalent in real-world market time.

### Reading the dashboard

- **Best bid** is the highest open buy price. **Best ask** is the lowest open sell price. The **bid–ask spread** is the ask minus the bid. A dash means the quote or spread is unavailable.
- **Market price** tracks the last simulated trade price at the end of each step. Hover over the chart to inspect a step.
- **Volume and depth** shows shares traded during each step and shares still waiting to buy or sell at the end of that step. **Shares traded** at the top totals volume across the entire run.
- **Trade history** shows the latest 50 trades, newest first. Expand **Trader balances** to see each trader's cash and inventory.

## Simulation API

When running the backend locally, open the [interactive API docs](http://127.0.0.1:8000/docs) to try the endpoints. Docker Compose exposes the dashboard only, so the API docs are unavailable on the host by default.

To reproduce the dashboard defaults, send this JSON body to `POST /simulation/start`. The API assigns any remaining slots in `trader_count` to noise traders, giving 20 in this example.

```json
{
  "trader_count": 33,
  "seed": 42,
  "num_steps": 200,
  "num_market_makers": 3,
  "num_momentum_traders": 5,
  "num_value_traders": 5
}
```

For a stock simulation, add `"symbol": "AAPL"` to the request body. The start, status, pause, and resume responses include `starting_quote` with the symbol, price in USD, and UTC timestamp (`as_of`). Omit `symbol` for the fixed $100 starting price.

| Endpoint | Purpose |
| --- | --- |
| `POST /simulation/start` | Start a run with the supplied settings. |
| `GET /simulation/status` | Check the run state and number of completed steps. |
| `POST /simulation/pause` | Pause a running simulation. |
| `POST /simulation/resume` | Continue a paused simulation. |
| `GET /simulation/results` | Read the full market history, trades, and trader balances so far. |

`POST /orders` and `GET /orders` use a separate order book. Manual orders have no effect on the simulation.

## Development checks

After installing the local dependencies, run these commands from the repository root.

```sh
python -m pytest backend
npm --prefix frontend run lint
npm --prefix frontend run build
```

## Project structure

```text
backend/             FastAPI routes, simulation controls, and tests
backend/simulation/  Trader strategies, order book, and simulation engine
frontend/            React and TypeScript dashboard built with Vite
docs/                Project documents
```
