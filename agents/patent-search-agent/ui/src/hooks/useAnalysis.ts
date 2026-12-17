import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { listAnalyses, createAnalysis } from "../api";

export function useAnalysis() {
  const qc = useQueryClient();
  const { data, isLoading: loadingList } = useQuery({ queryKey: ["analyses"], queryFn: () => listAnalyses() });

  const createMut = useMutation({
    mutationFn: (data: Record<string, unknown>) => createAnalysis(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["analyses"] }),
  });

  return {
    analyses: data?.analyses || [],
    total: data?.total || 0,
    isLoading: loadingList || createMut.isPending,
    create: createMut.mutateAsync,
  };
}
