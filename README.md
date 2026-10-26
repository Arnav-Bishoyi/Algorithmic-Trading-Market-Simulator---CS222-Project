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

The first run takes a minute or two while Docker downloads Node and installs the libraries. When you see a Vite "ready" message, open http://localhost:5173 in your browser.

After the first build, `docker compose up` is enough. Use `--build` again only when the Dockerfile or `package.json` changes.

### Stop the app
Press `Ctrl+C` in the terminal, or run `docker compose down` from the repo root.

### Hot reload
Code edits in `frontend/src/` appear in the browser automatically while the app is running.

## Project structure

```
backend/     Python code (API, simulation engine, backtesting, strategies, tests)
frontend/    React + TypeScript app (Vite)
docs/        Project documents
```