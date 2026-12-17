import { useState, useEffect, useCallback } from "react";
import { listPlaybookRules, createPlaybookRule, updatePlaybookRule, deletePlaybookRule } from "../api";
import type { PlaybookRule } from "../types";

export function usePlaybook() {
  const [rules, setRules] = useState<PlaybookRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listPlaybookRules();
      setRules(data as PlaybookRule[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load rules");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetch(); }, [fetch]);

  const create = async (rule: Partial<PlaybookRule>) => {
    await createPlaybookRule(rule);
    await fetch();
  };

  const update = async (id: string, data: Partial<PlaybookRule>) => {
    await updatePlaybookRule(id, data);
    await fetch();
  };

  const remove = async (id: string) => {
    await deletePlaybookRule(id);
    await fetch();
  };

  return { rules, loading, error, create, update, remove, refetch: fetch };
}
