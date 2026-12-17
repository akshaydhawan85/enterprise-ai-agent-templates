import { useState, useEffect, useCallback } from "react";
import { getCampaigns, createCampaign, launchCampaign, pauseCampaign, getCampaignROI } from "../api";
import type { Campaign, CampaignROI, PaginatedResponse } from "../types";

export function useCampaigns(statusFilter?: string) {
  const [data, setData] = useState<PaginatedResponse<Campaign> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getCampaigns(page, 20, statusFilter);
      setData(result);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const create = useCallback(
    async (campaignData: Partial<Campaign>) => {
      const result = await createCampaign(campaignData);
      await load();
      return result;
    },
    [load]
  );

  const launch = useCallback(
    async (id: string) => {
      await launchCampaign(id);
      await load();
    },
    [load]
  );

  const pause = useCallback(
    async (id: string) => {
      await pauseCampaign(id);
      await load();
    },
    [load]
  );

  const getROI = useCallback(async (id: string, model = "last_touch"): Promise<CampaignROI> => {
    return getCampaignROI(id, model);
  }, []);

  return { data, loading, error, page, setPage, reload: load, create, launch, pause, getROI };
}
