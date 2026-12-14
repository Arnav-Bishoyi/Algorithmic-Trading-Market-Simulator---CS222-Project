import { lazy, Suspense, useState } from "react";
import type { FormEvent } from "react";
import { useSimulation } from "./useSimulation";
import "./App.css";

const MarketCharts = lazy(() => import("./MarketCharts"));
const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const count = new Intl.NumberFormat("en-US");
const formatPrice = (value: number | null | undefined) => value == null ? "—" : currency.format(value);
const visibleTrades = 50;
const stocks = [
  ["AAPL", "Apple"],
  ["MSFT", "Microsoft"],
  ["NVDA", "NVIDIA"],
  ["TSLA", "Tesla"],
  ["AMZN", "Amazon"],
];
const quoteTime = new Intl.DateTimeFormat("en-US", {
  month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short",
});
const runFields = [
  { name: "num_steps", label: "Steps", initial: 200, min: 1, max: 1000 },
  { name: "seed", label: "Random seed", initial: 42, min: 0, max: Number.MAX_SAFE_INTEGER },
];
const agentFields = [
  { name: "noise_traders", label: "Noise traders", initial: 20, min: 0, max: 100 },
  { name: "num_market_makers", label: "Market makers", initial: 3, min: 0, max: 100 },
  { name: "num_momentum_traders", label: "Momentum traders", initial: 5, min: 0, max: 100 },
  { name: "num_value_traders", label: "Value traders", initial: 5, min: 0, max: 100 },
];
const fieldGroups = [
  { title: "New run settings", layout: "run-fields", fields: runFields },
  { title: "Agent mix", layout: "agent-fields", fields: agentFields },
];

function App() {
  const { status, results, newTradeCount, connectionError, commandError, pending, starting, sendCommand } = useSimulation();
  const [formError, setFormError] = useState<string | null>(null);
  const [selectedSymbol, setSelectedSymbol] = useState<string>();
  const quote = status?.starting_quote;
  const symbol = selectedSymbol ?? quote?.symbol ?? "";
  const chartSymbol = status?.status === "stopped" ? symbol : quote?.symbol;
  const company = stocks.find(([ticker]) => ticker === chartSymbol)?.[1];
  const priceTitle = company ? `${company} (${chartSymbol}) · Market price` : "Market price";
  const running = status?.status === "running";
  const paused = status?.status === "paused";
  const history = results?.history ?? [];
  const trades = results?.trades ?? [];
  const latest = history.at(-1);
  const tradedShares = history.reduce((total, step) => total + step.volume, 0);
  const connection = connectionError ? "offline" : status ? "online" : "connecting";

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
      symbol: symbol || undefined,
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
        <div>
          <h1>Market Simulator</h1>
          {quote && (
            <p className="run-quote">
              <strong>{quote.symbol} simulation</strong>
              <span>Started at {formatPrice(quote.price)}</span>
              <span>Yahoo Finance · <time dateTime={quote.as_of}>{quoteTime.format(new Date(quote.as_of))}</time></span>
            </p>
          )}
        </div>
        <span className="connection-status" data-connection={connection}>
          {connection === "online" ? "API connected" : connection === "offline" ? "API offline" : "Connecting to API"}
        </span>
      </header>

      <div className="desk-grid">
        <section className="quote-strip" aria-label="Market metrics">
          <div className="quote quote-price">
            <h2>Last price</h2>
            <strong>{formatPrice(latest?.price ?? quote?.price)}</strong>
          </div>
          <div className="quote quote-bid">
            <h2>Best bid</h2>
            <strong>{formatPrice(latest?.best_bid)}</strong>
          </div>
          <div className="quote quote-ask">
            <h2>Best ask</h2>
            <strong>{formatPrice(latest?.best_ask)}</strong>
          </div>
          <div className="quote quote-spread">
            <h2>Bid–ask spread</h2>
            <strong>{formatPrice(latest?.spread)}</strong>
          </div>
          <div className="quote">
            <h2>Shares traded</h2>
            <strong>{count.format(tradedShares)}</strong>
          </div>
          <div className="quote">
            <h2>Trades</h2>
            <strong>{count.format(trades.length)}</strong>
          </div>
        </section>

        <aside className="desk-rail" aria-label="Simulation">
          <section className="panel run-panel" aria-labelledby="controls-title">
            <header className="panel-heading">
              <h2 id="controls-title">Simulation controls</h2>
            </header>
            <form onSubmit={startRun} onChange={() => setFormError(null)}>
              {fieldGroups.map(({ title, layout, fields }) => (
                <fieldset className="simulation-fields" key={title} disabled={!status || running || pending}>
                  <legend>{title}</legend>
                  <div className={layout}>
                    {layout === "run-fields" && (
                      <label className="stock-field">
                        Starting price
                        <select name="symbol" value={symbol} onChange={(event) => setSelectedSymbol(event.target.value)}>
                          <option value="">Fixed · $100.00</option>
                          {stocks.map(([ticker, company]) => (
                            <option key={ticker} value={ticker}>{ticker} · {company}</option>
                          ))}
                        </select>
                        {symbol && (
                          <span className="stock-hint">The latest regular-session quote may be delayed. Traders simulate all later prices.</span>
                        )}
                      </label>
                    )}
                    {fields.map(({ name, label, initial, min, max }) => (
                      <label key={name}>
                        {label}
                        <input name={name} type="number" defaultValue={initial} min={min} max={max} step={1} required />
                      </label>
                    ))}
                  </div>
                </fieldset>
              ))}
              <div className="run-progress">
                <div className="run-status">
                  <strong className="status-label" data-state={status?.status} role="status">
                    {status?.status ?? (connectionError ? "Disconnected" : "Connecting")}
                  </strong>
                  {status && status.num_steps > 0 && (
                    <span>{status.steps_completed} / {status.num_steps} steps</span>
                  )}
                </div>
                <progress aria-label="Simulation progress" value={status?.steps_completed ?? 0} max={status?.num_steps || 1} />
              </div>
              <div className="simulation-actions">
                <button type="submit" className="primary" disabled={!status || running || pending}>
                  {starting && symbol ? "Fetching quote…" : paused || status?.status === "completed" ? "Start new run" : "Start simulation"}
                </button>
                <button type="button" disabled={(!running && !paused) || pending} onClick={() => void sendCommand(paused ? "resume" : "pause")}>
                  {paused ? "Resume" : "Pause"}
                </button>
              </div>
              {connectionError && <p className="error" role="alert">Could not reach the simulation API. Retrying automatically.</p>}
              {status?.status === "failed" && <p className="error" role="alert">The simulation failed. Start a new run to try again.</p>}
              {(formError || commandError) && <p className="error" role="alert">{formError ?? commandError}</p>}
            </form>
          </section>

          {results && (
            <details className="panel balance-panel">
              <summary>Trader balances</summary>
              <div className="table-container" role="region" aria-label="Trader balances table" tabIndex={0}>
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Trader</th>
                      <th scope="col" className="numeric">Cash</th>
                      <th scope="col" className="numeric">Inventory</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(results.ledgers).map(([trader, balance]) => (
                      <tr key={trader}>
                        <td>{trader}</td>
                        <td className="numeric">{currency.format(balance.cash)}</td>
                        <td className="numeric">{count.format(balance.inventory)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
        </aside>

        <div className="chart-stack">
          {history.length > 0 ? (
            <Suspense fallback={<p className="panel empty-state">Loading charts…</p>}>
              <MarketCharts history={history} priceTitle={priceTitle} />
            </Suspense>
          ) : (
            <section className="panel">
              <header className="panel-heading">
                <h2>{priceTitle}</h2>
                <span className="panel-meta">USD</span>
              </header>
              <p className="empty-state">
                {running ? "Waiting for the first market step…" : "Start a simulation to plot price, volume, and depth."}
              </p>
            </section>
          )}
        </div>

        <section className="panel trade-panel" aria-labelledby="trades-title">
          <header className="panel-heading">
            <h2 id="trades-title">Trade history</h2>
            {trades.length > visibleTrades && (
              <span className="panel-meta">Latest {visibleTrades} of {count.format(trades.length)}</span>
            )}
          </header>
          {trades.length === 0 ? <p className="empty-state">No trades yet.</p> : (
            <div className="table-container" role="region" aria-label="Recent trades" tabIndex={0}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Step</th>
                    <th scope="col">Buy order</th>
                    <th scope="col">Sell order</th>
                    <th scope="col" className="numeric">Price</th>
                    <th scope="col" className="numeric">Quantity</th>
                  </tr>
                </thead>
                <tbody>
                  {trades.slice(-visibleTrades).reverse().map((trade, index) => (
                    <tr
                      key={`${trade.buy_order_id}-${trade.sell_order_id}`}
                      className={index < Math.min(newTradeCount, 5) ? "new-trade" : undefined}
                    >
                      <td>{trade.timestamp}</td>
                      <td>{trade.buy_order_id}</td>
                      <td>{trade.sell_order_id}</td>
                      <td className="numeric">{currency.format(trade.price)}</td>
                      <td className="numeric">{count.format(trade.quantity)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}

export default App;
