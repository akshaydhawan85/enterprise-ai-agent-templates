import { useState, useCallback } from "react";
import { optimizeInventory, getInventory } from "../api";
import type { InventoryParams } from "../types";

export function useOptimizeInventory() {
  const [result, setResult] = useState<InventoryParams | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const optimize = useCallback(
    async (params: { product_id: string; service_level?: number }) => {
      setLoading(true);
      setError(null);
      try {
        const data = await optimizeInventory(params);
        setResult(data);
        return data;
      } catch (err: any) {
        setError(err.message);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  return { result, loading, error, optimize };
}

export function useInventory(productId: string | undefined) {
  const [inventory, setInventory] = useState<InventoryParams | null>(null);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    if (!productId) return;
    setLoading(true);
    try {
      const data = await getInventory(productId);
      setInventory(data);
    } catch {
      setInventory(null);
    } finally {
      setLoading(false);
    }
  }, [productId]);

  return { inventory, loading, refresh };
}
