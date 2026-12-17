import { useState, useEffect, useCallback } from "react";
import { listRFPs, createRFP, publishRFP, listProposals, submitProposal } from "../api";
import type { RFP, Proposal } from "../types";

export function useRFPs() {
  const [rfps, setRfps] = useState<RFP[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchRFPs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listRFPs();
      setRfps(data);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchRFPs(); }, [fetchRFPs]);

  const addRFP = useCallback(async (data: any) => {
    try {
      const rfp = await createRFP(data);
      await fetchRFPs();
      return rfp;
    } catch (e: any) {
      setError(e.message);
      return null;
    }
  }, [fetchRFPs]);

  const publish = useCallback(async (id: string) => {
    try {
      await publishRFP(id);
      await fetchRFPs();
    } catch (e: any) {
      setError(e.message);
    }
  }, [fetchRFPs]);

  const getProposals = useCallback(async (rfpId: string): Promise<Proposal[]> => {
    try {
      return await listProposals(rfpId);
    } catch (e: any) {
      setError(e.message);
      return [];
    }
  }, []);

  const addProposal = useCallback(async (rfpId: string, data: any) => {
    try {
      return await submitProposal(rfpId, data);
    } catch (e: any) {
      setError(e.message);
      return null;
    }
  }, []);

  return { rfps, loading, error, fetchRFPs, addRFP, publish, getProposals, addProposal };
}
