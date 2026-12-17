import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getReviewQueue, createDecision, getDecisions, initTAR, getNextTARBatch, getTARMetrics, runElusionTest } from "../api";
import type { ReviewDecision } from "../types";

export function useReviewQueue(matterId: string | undefined, method = "tar") {
  return useQuery({
    queryKey: ["review-queue", matterId, method],
    queryFn: () => getReviewQueue(matterId!, 50, method).then((r) => r.data),
    enabled: !!matterId,
  });
}

export function useCreateDecision(matterId: string, docId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<ReviewDecision>) => createDecision(matterId, docId, data).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["decisions", matterId, docId] });
      qc.invalidateQueries({ queryKey: ["document", matterId, docId] });
      qc.invalidateQueries({ queryKey: ["review-queue"] });
    },
  });
}

export function useDecisions(matterId: string | undefined, docId: string | undefined) {
  return useQuery({
    queryKey: ["decisions", matterId, docId],
    queryFn: () => getDecisions(matterId!, docId!).then((r) => r.data),
    enabled: !!matterId && !!docId,
  });
}

export function useInitTAR(matterId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: { recall_target: number; method: string }) => initTAR(matterId, data).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tar-metrics"] }),
  });
}

export function useTARMetrics(matterId: string | undefined) {
  return useQuery({
    queryKey: ["tar-metrics", matterId],
    queryFn: () => getTARMetrics(matterId!).then((r) => r.data),
    enabled: !!matterId,
  });
}

export function useElusionTest(matterId: string) {
  return useMutation({
    mutationFn: (sampleSize: number) => runElusionTest(matterId, sampleSize).then((r) => r.data),
  });
}
