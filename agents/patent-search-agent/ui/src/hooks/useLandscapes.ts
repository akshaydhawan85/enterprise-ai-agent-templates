import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { listLandscapes, createLandscape } from "../api";

export function useLandscapes() {
  const qc = useQueryClient();
  const { data, isLoading: loadingList } = useQuery({ queryKey: ["landscapes"], queryFn: () => listLandscapes() });

  const createMut = useMutation({
    mutationFn: (data: Record<string, unknown>) => createLandscape(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["landscapes"] }),
  });

  return {
    landscapes: data?.landscapes || [],
    total: data?.total || 0,
    isLoading: loadingList || createMut.isPending,
    create: createMut.mutateAsync,
  };
}
