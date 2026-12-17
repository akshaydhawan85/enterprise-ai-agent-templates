import { useEffect, useState, useCallback } from "react";
import { listProducts, getProduct, getDemandHistory } from "../api";
import type { Product, DemandRecord } from "../types";

export function useProducts(params?: string) {
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listProducts(params);
      setProducts(data);
      setError(null);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [params]);

  useEffect(() => { refresh(); }, [refresh]);

  return { products, loading, error, refresh };
}

export function useProduct(productId: string | undefined) {
  const [product, setProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!productId) return;
    setLoading(true);
    getProduct(productId)
      .then(setProduct)
      .finally(() => setLoading(false));
  }, [productId]);

  return { product, loading };
}

export function useDemandHistory(productId: string | undefined) {
  const [history, setHistory] = useState<DemandRecord[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!productId) return;
    setLoading(true);
    getDemandHistory(productId)
      .then(setHistory)
      .finally(() => setLoading(false));
  }, [productId]);

  return { history, loading };
}
