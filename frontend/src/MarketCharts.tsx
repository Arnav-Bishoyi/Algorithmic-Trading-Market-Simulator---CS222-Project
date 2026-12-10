import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { MarketStep } from "./useSimulation";

export default function MarketCharts({ history }: { history: MarketStep[] }) {
  const showDot = history.length === 1;

  return (
    <>
      <section className="panel">
        <h2>Market price</h2>
        <div className="chart-container">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={history}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="step" allowDecimals={false} />
              <YAxis width={76} domain={["auto", "auto"]} tickFormatter={(value: number) => `$${value.toFixed(2)}`} />
              <Tooltip labelFormatter={(step) => `Step ${step}`} />
              <Line dataKey="price" stroke="#2563eb" strokeWidth={2} dot={showDot} isAnimationActive={false} name="Last price" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="panel">
        <h2>Trading volume and order book depth</h2>
        <div className="chart-container">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={history}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="step" allowDecimals={false} />
              <YAxis width={76} allowDecimals={false} />
              <Tooltip labelFormatter={(step) => `Step ${step}`} />
              <Legend />
              <Line dataKey="volume" stroke="#2563eb" strokeWidth={2} dot={showDot} isAnimationActive={false} name="Shares traded" />
              <Line dataKey="bid_depth" stroke="#15803d" dot={showDot} isAnimationActive={false} name="Bid depth" />
              <Line dataKey="ask_depth" stroke="#dc2626" dot={showDot} isAnimationActive={false} name="Ask depth" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>
    </>
  );
}
