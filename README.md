# Algorithmic-Trading-Market-Simulator---CS222-Project

# Interactive Stock Exchange and Algorithmic Trading Simulator

## Team Members
- Arnav Bishoyi, netid: bishoyi2
- Aaron Varghese
- Ashwin Priyadarshi
- Raju Arisetty



## Running the project

### Prerequisites
Docker Desktop installed and running

### Start the app
From the repo root:

```
docker compose up --build
```

Docker Compose starts both the React dashboard and the FastAPI backend. When Vite is ready, open http://localhost:5173, choose the run settings, and select **Start simulation**.

After the first build, `docker compose up` is enough for frontend edits. Rebuild after changing backend code or either service's dependencies.

### Stop the app
Press `Ctrl+C` in the terminal, or run `docker compose down` from the repo root.

### Hot reload
Code edits in `frontend/src/` appear in the browser automatically while the app is running.

## Run the market simulation API

From the repo root, install the backend dependencies and start the FastAPI app.

```sh
python -m pip install -r backend/requirements.txt
python -m uvicorn api_prototype:app --app-dir backend
```

Open the interactive API docs at http://127.0.0.1:8000/docs. A sample request for `POST /simulation/start` runs 200 steps with 20 noise traders, 3 market makers, 5 momentum traders, and 5 value traders.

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

Use `GET /simulation/status` to track progress and `GET /simulation/results` to read market history, trades, and trader balances as they accumulate. `POST /simulation/pause` and `POST /simulation/resume` control the current run. Starting a new run after pausing or finishing replaces the in-memory results. The `/orders` routes use a separate order book for manually submitted orders.

To run the dashboard without Docker, leave the API running and open a second terminal at the repo root.

```sh
npm --prefix frontend ci
npm --prefix frontend run dev
```

Vite proxies the dashboard's simulation requests to port 8000. Set `SIMULATION_API_TARGET` when starting Vite if the API runs at a different address. To check a production build, run `npm --prefix frontend run build`.

## Project structure

```
backend/     Python code (API, simulation engine, backtesting, strategies, tests)
frontend/    React + TypeScript app (Vite)
docs/        Project documents
```
