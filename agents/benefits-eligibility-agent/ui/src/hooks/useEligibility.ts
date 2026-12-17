import { useState, useCallback } from 'react';
import { determineEligibility, getIncomeBreakdown, agentChat } from '../api';
import type { EligibilityResponse, IncomeBreakdown, ProgramType } from '../types';

export function useEligibility() {
  const [eligibility, setEligibility] = useState<EligibilityResponse | null>(null);
  const [incomeBreakdown, setIncomeBreakdown] = useState<IncomeBreakdown | null>(null);
  const [agentReply, setAgentReply] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const determine = useCallback(async (applicationId: string, programs?: ProgramType[]) => {
    setLoading(true);
    setError(null);
    try {
      const data = await determineEligibility(applicationId, programs);
      setEligibility(data);
      return data;
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchIncome = useCallback(async (applicationId: string) => {
    setLoading(true);
    try {
      const data = await getIncomeBreakdown(applicationId);
      setIncomeBreakdown(data);
      return data;
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  const chat = useCallback(async (message: string, applicationId?: string) => {
    setLoading(true);
    try {
      const data = await agentChat(message, applicationId);
      setAgentReply(data.reply);
      return data;
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { eligibility, incomeBreakdown, agentReply, loading, error, determine, fetchIncome, chat };
}
