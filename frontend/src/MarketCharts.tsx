import {
  Area, AreaChart, Bar, CartesianGrid, ComposedChart, Cross, Line,
  ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
  useActiveTooltipCoordinate, useActiveTooltipDataPoints, usePlotArea, useYAxisScale,
} from "recharts";
import type { MarketStep } from "./useSimulation";

const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const shares = new Intl.NumberFormat("en-US");
const axisTick = { fill: "var(--muted)", fontFamily: "var(--mono)", fontSize: 11 };
const chartMargin = { top: 12, right: 4, bottom: 4, left: 8 };
const tooltipStyle = {
  background: "var(--surface-raised)",
  border: "1px solid var(--border)",
  fontFamily: "var(--mono)",
  fontSize: 12,
};

function PriceAxisTick({ x, y, payload, lastPrice }: { x?: number; y?: number; payload?: { value: number }; lastPrice: number }) {
  const markerY = useYAxisScale()?.(lastPrice);
  if (x == null || y == null || !payload || markerY == null || Math.abs(markerY - y) < 16) return null;

  return <text {...axisTick} x={x} y={y} dominantBaseline="central">{currency.format(payload.value)}</text>;
}

function LastPriceTag({ price, viewBox }: { price: number; viewBox?: { x: number; y: number; width: number } }) {
  if (!viewBox) return null;

  const left = viewBox.x + viewBox.width + 4;
  return (
    <g className="last-price-tag" pointerEvents="none">
      <rect x={left} y={viewBox.y - 9} width={72} height={18} fill="var(--price)" />
      <text x={left + 36} y={viewBox.y} dominantBaseline="central" textAnchor="middle"
        fill="var(--desk)" fontFamily="var(--mono)" fontSize={11} fontWeight={600}>
        {currency.format(price)}
      </text>
    </g>
  );
}

function PriceCrosshair() {
  const coordinate = useActiveTooltipCoordinate();
  const step = useActiveTooltipDataPoints<MarketStep>()?.[0];
  const plot = usePlotArea();
  const priceScale = useYAxisScale();
  const y = step ? priceScale?.(step.price) : undefined;
  if (!coordinate || !plot || y == null) return null;

  return (
    <Cross
      x={coordinate.x}
      y={y}
      top={plot.y}
      left={plot.x}
      width={plot.width}
      height={plot.height}
      stroke="var(--crosshair)"
      strokeDasharray="4 4"
      pointerEvents="none"
    />
  );
}

export default function MarketCharts({ history, priceTitle }: { history: MarketStep[]; priceTitle: string }) {
  const last = history.at(-1);
  if (!last) return null;

  const showDot = history.length === 1;
  const ticks = Array.from(new Set(Array.from({ length: 6 }, (_, index) => Math.round(last.step * index / 5))));
  const stepDomain: [number, number] = [0, Math.max(last.step, 1)];
  const prices = history.map(({ price }) => price);
  const low = Math.min(...prices);
  const high = Math.max(...prices);
  const pricePadding = Math.max((high - low) * 0.12, 0.02);

  return (
    <>
      <section className="panel" aria-labelledby="price-title">
        <header className="panel-heading">
          <h2 id="price-title">{priceTitle}</h2>
          <span className="panel-meta">USD</span>
        </header>
        <div className="chart-viewport price-chart">
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <AreaChart data={history} margin={chartMargin} title={`${priceTitle} by simulation step`}>
              <defs>
                <linearGradient id="price-area-fill" x1="0" x2="0" y1="0" y2="1">
                  <stop offset="0%" stopColor="var(--price)" stopOpacity={0.18} />
                  <stop offset="100%" stopColor="var(--price)" stopOpacity={0.015} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="var(--grid)" vertical={false} />
              <XAxis dataKey="step" type="number" domain={stepDomain} ticks={ticks} tick={axisTick} tickLine={false} axisLine={{ stroke: "var(--border)" }} tickMargin={8} />
              <YAxis orientation="right" width={84} domain={[Math.max(0, low - pricePadding), high + pricePadding]} tickCount={5}
                tick={<PriceAxisTick lastPrice={last.price} />} tickLine={false} axisLine={false} />
              <Tooltip
                cursor={<PriceCrosshair />}
                contentStyle={tooltipStyle}
                labelStyle={{ color: "var(--muted)" }}
                labelFormatter={(step) => `Step ${step}`}
                formatter={(value) => typeof value === "number" ? currency.format(value) : String(value ?? "")}
              />
              <Area dataKey="price" name="Price" stroke="var(--price)" strokeWidth={2}
                fill="url(#price-area-fill)" dot={false} activeDot={{ r: 4, fill: "var(--price)", stroke: "var(--surface)", strokeWidth: 2 }} isAnimationActive={false} />
              <ReferenceLine y={last.price} stroke="var(--price-marker)" strokeDasharray="3 4"
                label={<LastPriceTag price={last.price} />} />
              <ReferenceDot x={last.step} y={last.price} r={3} fill="var(--price)" stroke="var(--surface)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="panel" aria-labelledby="activity-title">
        <header className="panel-heading activity-heading">
          <h2 id="activity-title">Volume and depth</h2>
          <ul className="series-key" aria-label="Chart series">
            <li className="volume-key">Shares traded</li>
            <li className="bid-key">Bid depth</li>
            <li className="ask-key">Ask depth</li>
          </ul>
        </header>
        <div className="chart-viewport activity-chart">
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <ComposedChart data={history} margin={chartMargin} title="Trading volume and order book depth by step">
              <CartesianGrid stroke="var(--grid)" vertical={false} />
              <XAxis dataKey="step" type="number" domain={stepDomain} ticks={ticks} tick={axisTick} tickLine={false} axisLine={{ stroke: "var(--border)" }} tickMargin={8} />
              <YAxis orientation="right" width={84} allowDecimals={false} tickCount={4}
                tick={axisTick} tickLine={false} axisLine={false} tickFormatter={(value: number) => shares.format(value)} />
              <Tooltip
                cursor={{ stroke: "var(--crosshair)", strokeDasharray: "4 4" }}
                contentStyle={tooltipStyle}
                labelStyle={{ color: "var(--muted)" }}
                labelFormatter={(step) => `Step ${step}`}
                formatter={(value) => typeof value === "number" ? shares.format(value) : String(value ?? "")}
              />
              <Bar dataKey="volume" fill="var(--volume)" fillOpacity={0.55} maxBarSize={8} isAnimationActive={false} name="Shares traded" />
              <Line dataKey="bid_depth" stroke="var(--bid)" strokeWidth={1.5} dot={showDot} isAnimationActive={false} name="Bid depth" />
              <Line dataKey="ask_depth" stroke="var(--ask)" strokeWidth={1.5} strokeDasharray="4 2" dot={showDot} isAnimationActive={false} name="Ask depth" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </section>
    </>
  );
}
