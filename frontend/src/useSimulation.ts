import { useEffect, useRef, useState } from "react";

type SimulationState = "stopped" | "running" | "paused" | "completed" | "failed";
type SimulationCommand = "start" | "pause" | "resume";

export type SimulationConfig = {
  symbol?: string;
  trader_count: number;
  seed: number;
  num_steps: number;
  num_market_makers: number;
  num_momentum_traders: number;
  num_value_traders: number;
};

type SimulationStatus = {
  status: SimulationState;
  starting_quote?: { symbol: string; price: number; as_of: string };
  trader_count: number;
  seed: number;
  steps_completed: number;
  num_steps: number;
};

export type MarketStep = {
  step: number;
  price: number;
  best_bid: number | null;
  best_ask: number | null;
  spread: number | null;
  volume: number;
  bid_depth: number;
  ask_depth: number;
};

type Trade = {
  buy_order_id: number;
  sell_order_id: number;
  price: number;
  quantity: number;
  timestamp: number;
};

type SimulationResults = {
  history: MarketStep[];
  trades: Trade[];
  ledgers: Record<string, { cash: number; inventory: number }>;
};

type ResultsUpdate = {
  results: SimulationResults;
  newTradeCount: number;
};

async function apiRequest<T>(endpoint: string, options: RequestInit): Promise<T> {
  const response = await fetch(`./api/simulation/${endpoint}`, {
    cache: "no-store",
    ...options,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    const detail = typeof error?.detail === "string" ? error.detail : error?.detail?.[0]?.msg;
    throw new Error(detail ?? `Simulation API returned HTTP ${response.status}.`);
  }

  return response.json() as Promise<T>;
}

export function useSimulation() {
  const [status, setStatus] = useState<SimulationStatus | null>(null);
  const [update, setUpdate] = useState<ResultsUpdate | null>(null);
  const [connectionError, setConnectionError] = useState(false);
  const [commandError, setCommandError] = useState<string | null>(null);
  const [pendingCommand, setPendingCommand] = useState<SimulationCommand | null>(null);
  const activeRequest = useRef<AbortController | null>(null);
  const lastResultsKey = useRef<string | null>(null);

  useEffect(() => {
    async function refresh() {
      if (activeRequest.current) return;

      const request = new AbortController();
      activeRequest.current = request;
      try {
        const nextStatus = await apiRequest<SimulationStatus>("status", { signal: request.signal });
        if (request.signal.aborted) return;
        setStatus(nextStatus);

        const key = JSON.stringify(nextStatus);
        if (nextStatus.status === "stopped" || nextStatus.status === "failed") {
          setUpdate(null);
          lastResultsKey.current = null;
        } else if (key !== lastResultsKey.current) {
          const nextResults = await apiRequest<SimulationResults>("results", { signal: request.signal });
          if (request.signal.aborted) return;
          setUpdate((previous) => ({
            results: nextResults,
            newTradeCount: previous ? Math.max(0, nextResults.trades.length - previous.results.trades.length) : 0,
          }));
          lastResultsKey.current = key;
        }
        setConnectionError(false);
      } catch {
        if (!request.signal.aborted) setConnectionError(true);
      } finally {
        if (activeRequest.current === request) activeRequest.current = null;
      }
    }

    void refresh();
    const interval = window.setInterval(() => void refresh(), 1000);
    return () => {
      window.clearInterval(interval);
      activeRequest.current?.abort();
      activeRequest.current = null;
    };
  }, []);

  async function sendCommand(command: SimulationCommand, config?: SimulationConfig) {
    if (pendingCommand) return;
    activeRequest.current?.abort();
    const request = new AbortController();
    activeRequest.current = request;
    setPendingCommand(command);
    setCommandError(null);

    try {
      const nextStatus = await apiRequest<SimulationStatus>(command, {
        method: "POST",
        signal: request.signal,
        ...(config && {
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(config),
        }),
      });
      if (request.signal.aborted) return;
      if (command === "start") {
        lastResultsKey.current = null;
        setUpdate(null);
      }
      setStatus(nextStatus);
      setConnectionError(false);
    } catch (error) {
      if (!request.signal.aborted) {
        setCommandError(error instanceof Error ? error.message : "The simulation command failed.");
      }
    } finally {
      if (activeRequest.current === request) {
        activeRequest.current = null;
        setPendingCommand(null);
      }
    }
  }

  return {
    status,
    results: update?.results ?? null,
    newTradeCount: update?.newTradeCount ?? 0,
    connectionError,
    commandError,
    pending: pendingCommand !== null,
    starting: pendingCommand === "start",
    sendCommand,
  };
}
