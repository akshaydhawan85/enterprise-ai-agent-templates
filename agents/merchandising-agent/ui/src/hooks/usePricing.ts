import { useState, useCallback } from "react";
import { optimizePrice } from "../api";
import type { PriceOptimizationResult } from "../types";

interface UsePricingReturn {
  optimization: PriceOptimizationResult | null;
  loading: boolean;
  error: string | null;
  runOptimization: (productId: string, priceZone?: string, includePromo?: boolean) => Promise<void>;
}

export function usePricing(): UsePricingReturn {
  const [optimization, setOptimization] = useState<PriceOptimizationResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runOptimization = useCallback(
    async (productId: string, priceZone?: string, includePromo?: boolean) => {
      setLoading(true);
      setError(null);
      try {
        const data = await optimizePrice(productId, priceZone, undefined, undefined, includePromo);
        setOptimization(data);
      } catch (err) {
        const message = err instanceof Error ? err.message : "Price optimization failed";
        setError(message);
      } finally {
        setLoading(false);
      }
    },
    []
  );

  return { optimization, loading, error, runOptimization };
}
