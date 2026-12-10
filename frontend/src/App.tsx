import { lazy, Suspense, useState } from "react";
import type { FormEvent } from "react";
import { useSimulation } from "./useSimulation";
import "./App.css";

const MarketCharts = lazy(() => import("./MarketCharts"));
const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const count = new Intl.NumberFormat("en-US");
const visibleTrades = 50;
const fields = [
  { name: "num_steps", label: "Steps", initial: 200, min: 1, max: 1000 },
  { name: "seed", label: "Random seed", initial: 42, min: 0, max: Number.MAX_SAFE_INTEGER },
  { name: "noise_traders", label: "Noise traders", initial: 20, min: 0, max: 100 },
  { name: "num_market_makers", label: "Market makers", initial: 3, min: 0, max: 100 },
  { name: "num_momentum_traders", label: "Momentum traders", initial: 5, min: 0, max: 100 },
  { name: "num_value_traders", label: "Value traders", initial: 5, min: 0, max: 100 },
];

function App() {
  const { status, results, connectionError, commandError, pending, sendCommand } = useSimulation();
  const [formError, setFormError] = useState<string | null>(null);
  const running = status?.status === "running";
  const paused = status?.status === "paused";
  const history = results?.history ?? [];
  const trades = results?.trades ?? [];
  const latest = history.at(-1);
  const tradedShares = history.reduce((total, step) => total + step.volume, 0);

  function startRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const num_market_makers = Number(form.get("num_market_makers"));
    const num_momentum_traders = Number(form.get("num_momentum_traders"));
    const num_value_traders = Number(form.get("num_value_traders"));
    const trader_count = Number(form.get("noise_traders")) + num_market_makers + num_momentum_traders + num_value_traders;
    if (trader_count < 1 || trader_count > 100) {
      setFormError("Choose between 1 and 100 traders in total.");
      return;
    }
    setFormError(null);
    void sendCommand("start", {
      trader_count,
      seed: Number(form.get("seed")),
      num_steps: Number(form.get("num_steps")),
      num_market_makers,
      num_momentum_traders,
      num_value_traders,
    });
  }

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <h1>Market Simulator</h1>
      </header>

      <section className="panel">
        <h2>Simulation controls</h2>
        <div className="run-status">
          <strong className="status-label" role="status">
            {status?.status ?? (connectionError ? "Disconnected" : "Connecting")}
          </strong>
          {status && status.num_steps > 0 && (
            <span>{status.steps_completed} / {status.num_steps} steps</span>
          )}
        </div>
        {connectionError && <p className="error" role="alert">Could not reach the simulation API. Retrying automatically.</p>}
        {status?.status === "failed" && <p className="error" role="alert">The simulation failed. Start a new run to try again.</p>}
        <form onSubmit={startRun} onChange={() => setFormError(null)}>
          <fieldset className="simulation-fields" disabled={!status || running || pending}>
            <legend className="visually-hidden">New run settings</legend>
            {fields.map(({ name, label, initial, min, max }) => (
              <label key={name}>
                {label}
                <input name={name} type="number" defaultValue={initial} min={min} max={max} step={1} required />
              </label>
            ))}
          </fieldset>
          <div className="simulation-actions">
            <button type="submit" className="primary" disabled={!status || running || pending}>
              {paused || status?.status === "completed" ? "Start new run" : "Start simulation"}
            </button>
            <button type="button" disabled={(!running && !paused) || pending} onClick={() => void sendCommand(paused ? "resume" : "pause")}>
              {paused ? "Resume" : "Pause"}
            </button>
          </div>
          {(formError || commandError) && <p className="error" role="alert">{formError ?? commandError}</p>}
        </form>
      </section>

      <section className="metrics" aria-label="Market metrics">
        <div className="metric-card">
          <h2>Last price</h2>
          <strong>{latest ? currency.format(latest.price) : "—"}</strong>
        </div>
        <div className="metric-card">
          <h2>Bid–ask spread</h2>
          <strong>{latest?.spread != null ? currency.format(latest.spread) : "—"}</strong>
        </div>
        <div className="metric-card">
          <h2>Shares traded</h2>
          <strong>{count.format(tradedShares)}</strong>
        </div>
        <div className="metric-card">
          <h2>Trades</h2>
          <strong>{count.format(trades.length)}</strong>
        </div>
      </section>

      {history.length > 0 && (
        <Suspense fallback={<p className="panel">Loading charts…</p>}>
          <MarketCharts history={history} />
        </Suspense>
      )}

      <section className="panel">
        <h2>Trade history</h2>
        {trades.length === 0 ? <p>No trades yet.</p> : (
          <div className="table-container">
            <table>
              {trades.length > visibleTrades && (
                <caption>Latest {visibleTrades} of {count.format(trades.length)} trades</caption>
              )}
              <thead>
                <tr>
                  <th scope="col">Step</th>
                  <th scope="col">Buy order</th>
                  <th scope="col">Sell order</th>
                  <th scope="col">Price</th>
                  <th scope="col">Quantity</th>
                </tr>
              </thead>
              <tbody>
                {trades.slice(-visibleTrades).reverse().map((trade) => (
                  <tr key={`${trade.buy_order_id}-${trade.sell_order_id}`}>
                    <td>{trade.timestamp}</td>
                    <td>{trade.buy_order_id}</td>
                    <td>{trade.sell_order_id}</td>
                    <td>{currency.format(trade.price)}</td>
                    <td>{count.format(trade.quantity)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {results && (
        <details className="panel">
          <summary>Trader balances</summary>
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th scope="col">Trader</th>
                  <th scope="col">Cash</th>
                  <th scope="col">Inventory</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(results.ledgers).map(([trader, balance]) => (
                  <tr key={trader}>
                    <td>{trader}</td>
                    <td>{currency.format(balance.cash)}</td>
                    <td>{count.format(balance.inventory)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </main>
  );
}

export default App;
