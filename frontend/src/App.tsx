
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";
import { sampleBacktest } from "./data/backtestData";
import "./App.css";

function App() {
  const { metrics, benchmark, equity_curve, trades } = sampleBacktest;

  const money = (value: number) =>
    value.toLocaleString("en-US", {
      style: "currency",
      currency: "USD",
    });

  const percent = (value: number) =>
    `${(value * 100).toFixed(1)}%`;

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <h1>Trading Strategy Backtest</h1>
        <p>Portfolio performance and trade history</p>
        <span className="demo-label">
          Sample data — not a real backtest
        </span>
      </header>

      <section className="metrics">
        <div className="metric-card">
          <h2>Total Return</h2>
          <strong>{percent(metrics.total_return)}</strong>
        </div>
        <div className="metric-card">
          <h2>Maximum Drawdown</h2>
          <strong>{percent(metrics.max_drawdown)}</strong>
        </div>
        <div className="metric-card">
          <h2>Sharpe Ratio</h2>
          <strong>{metrics.sharpe.toFixed(2)}</strong>
        </div>
        <div className="metric-card">
          <h2>Number of Trades</h2>
          <strong>{metrics.num_trades ?? trades.length}</strong>
        </div>
      </section>

      <section className="panel">
        <h2>Portfolio Equity Curve</h2>
        <p>Portfolio value over time (USD)</p>

        <div className="chart-container">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={equity_curve}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="date" />
              <YAxis
                width={75}
                tickFormatter={(value: number) =>
                  `$${(value / 1000).toFixed(1)}k`
                }
              />
              <Tooltip
                formatter={(value) =>
                  typeof value === "number"
                    ? money(value)
                    : String(value ?? "")
                }
              />
              <Line
                type="monotone"
                dataKey="value"
                stroke="#2563eb"
                strokeWidth={3}
                dot={false}
                name="Portfolio Value"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="panel">
        <h2>Trade History</h2>
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Side</th>
                <th>Price</th>
                <th>Quantity</th>
              </tr>
            </thead>
            <tbody>
              {trades.map((trade, index) => (
                <tr key={index}>
                  <td>{trade.date}</td>
                  <td>
                    <span className={`trade-${trade.side}`}>
                      {trade.side.toUpperCase()}
                    </span>
                  </td>
                  <td>{money(trade.price)}</td>
                  <td>{trade.quantity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h2>Benchmark Comparison</h2>
        <div className="comparison">
          <p>
            Strategy Return:
            <strong> {percent(metrics.total_return)}</strong>
          </p>
          <p>
            Buy-and-Hold Return:
            <strong> {percent(benchmark.total_return)}</strong>
          </p>
        </div>
      </section>
    </main>
  );
}

export default App;
