import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { listSearches, createSearch } from "../api";

export function useSearches() {
  const qc = useQueryClient();
  const { data, isLoading: loadingList } = useQuery({ queryKey: ["searches"], queryFn: () => listSearches() });

  const createMut = useMutation({
    mutationFn: (data: Record<string, unknown>) => createSearch(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["searches"] }),
  });

  return {
    searches: data?.searches || [],
    total: data?.total || 0,
    isLoading: loadingList || createMut.isPending,
    create: createMut.mutateAsync,
  };
}
