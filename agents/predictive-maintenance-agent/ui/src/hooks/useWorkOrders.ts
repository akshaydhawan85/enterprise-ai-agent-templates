import { useEffect, useState, useCallback } from "react";
import type { WorkOrder } from "../types";
import { getWorkOrders, createWorkOrder, updateWorkOrder, completeWorkOrder } from "../api";

export function useWorkOrders(params?: Record<string, string>) {
  const [orders, setOrders] = useState<WorkOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    setLoading(true);
    getWorkOrders(params)
      .then(setOrders)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [params]);

  useEffect(refresh, [refresh]);

  const create = useCallback(async (body: Partial<WorkOrder>) => {
    const wo = await createWorkOrder(body);
    setOrders((prev) => [wo, ...prev]);
    return wo;
  }, []);

  const update = useCallback(async (id: string, body: Partial<WorkOrder>) => {
    const wo = await updateWorkOrder(id, body);
    setOrders((prev) => prev.map((o) => (o.id === id ? wo : o)));
    return wo;
  }, []);

  const complete = useCallback(async (id: string, body: Partial<WorkOrder>) => {
    const wo = await completeWorkOrder(id, body);
    setOrders((prev) => prev.map((o) => (o.id === id ? wo : o)));
    return wo;
  }, []);

  return { orders, loading, error, refresh, create, update, complete };
}
