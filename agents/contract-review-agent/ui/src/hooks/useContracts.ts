import { useState, useEffect, useCallback } from "react";
import { listContracts, getContract, deleteContract } from "../api";
import type { Contract, ContractDetail } from "../types";

export function useContracts(page = 1) {
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listContracts(page);
      setContracts(data.items as Contract[]);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load contracts");
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => { fetch(); }, [fetch]);

  return { contracts, total, loading, error, refetch: fetch };
}

export function useContract(contractId: string | null) {
  const [contract, setContract] = useState<ContractDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!contractId) return;
    setLoading(true);
    getContract(contractId)
      .then((data) => setContract(data as ContractDetail))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed"))
      .finally(() => setLoading(false));
  }, [contractId]);

  return { contract, loading, error };
}
