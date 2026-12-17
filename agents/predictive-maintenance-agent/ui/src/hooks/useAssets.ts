import { useEffect, useState, useCallback } from "react";
import type { Asset } from "../types";
import { getAssets, getAsset, createAsset, updateAsset } from "../api";

export function useAssets(params?: Record<string, string>) {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    setLoading(true);
    setError(null);
    getAssets(params)
      .then(setAssets)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [params]);

  useEffect(refresh, [refresh]);

  return { assets, loading, error, refresh };
}

export function useAsset(id: string | null) {
  const [asset, setAsset] = useState<Asset | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getAsset(id)
      .then(setAsset)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [id]);

  const update = useCallback(
    async (body: Partial<Asset>) => {
      if (!id) return;
      const updated = await updateAsset(id, body);
      setAsset(updated);
      return updated;
    },
    [id]
  );

  return { asset, loading, error, update };
}

export function useCreateAsset() {
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const create = useCallback(async (body: Partial<Asset>) => {
    setCreating(true);
    setError(null);
    try {
      return await createAsset(body);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Unknown error");
      return null;
    } finally {
      setCreating(false);
    }
  }, []);

  return { create, creating, error };
}
