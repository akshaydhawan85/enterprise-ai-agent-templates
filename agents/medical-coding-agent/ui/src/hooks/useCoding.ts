/** Hook for coding operations. */

import { useCallback, useState } from 'react';
import api from '../api';
import type { CodingResponse } from '../types';

export function useCoding() {
  const [codingResult, setCodingResult] = useState<CodingResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const autoCode = useCallback(async (encounterId: string, forceRecode = false): Promise<CodingResponse> => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.post('/coding/auto-code', {
        encounter_id: encounterId,
        force_recode: forceRecode,
      });
      setCodingResult(res.data);
      return res.data;
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Coding failed';
      setError(msg);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  const agentCode = useCallback(async (encounterId: string): Promise<Record<string, unknown>> => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.post('/coding/agent-code', { encounter_id: encounterId });
      return res.data;
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Agent coding failed';
      setError(msg);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { codingResult, loading, error, autoCode, agentCode };
}
