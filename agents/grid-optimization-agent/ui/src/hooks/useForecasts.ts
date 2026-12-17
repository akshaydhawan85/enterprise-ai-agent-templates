import { useState, useCallback } from "react";
import { chatWithAgent } from "../api";
import type { AgentResponse } from "../types";

export function useForecasts() {
  const [forecasts, setForecasts] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const generateForecast = useCallback(async (zoneName: string, temperatureF: number, hour: number) => {
    setLoading(true);
    setError(null);
    try {
      const resp: AgentResponse = await chatWithAgent(
        `Generate a load forecast for zone ${zoneName} at ${temperatureF}F for hour ${hour}`,
      );
      const parsed = resp.tool_calls.length > 0 ? resp.tool_calls[0] : { output: resp.response };
      setForecasts((prev) => [...prev, parsed as Record<string, unknown>]);
      return resp;
    } catch (e) {
      setError(String(e));
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  return { forecasts, loading, error, generateForecast };
}
