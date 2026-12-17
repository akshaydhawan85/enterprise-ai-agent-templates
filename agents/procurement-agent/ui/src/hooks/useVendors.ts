import { useState, useEffect, useCallback } from "react";
import { listVendors, getVendor, evaluateVendor, createVendor } from "../api";
import type { Vendor, VendorEvaluation } from "../types";

export function useVendors() {
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchVendors = useCallback(async (params?: Record<string, string>) => {
    setLoading(true);
    setError(null);
    try {
      const data = await listVendors(params);
      setVendors(data);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchVendors(); }, [fetchVendors]);

  const evaluate = useCallback(async (vendorId: string, weights?: Record<string, number>): Promise<VendorEvaluation | null> => {
    try {
      const result = await evaluateVendor(vendorId, { vendor_id: vendorId, ...weights });
      await fetchVendors(); // Refresh list
      return result;
    } catch (e: any) {
      setError(e.message);
      return null;
    }
  }, [fetchVendors]);

  const addVendor = useCallback(async (data: any) => {
    try {
      const vendor = await createVendor(data);
      await fetchVendors();
      return vendor;
    } catch (e: any) {
      setError(e.message);
      return null;
    }
  }, [fetchVendors]);

  return { vendors, loading, error, fetchVendors, evaluate, addVendor };
}
