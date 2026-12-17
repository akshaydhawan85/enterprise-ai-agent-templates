import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { listMatters, getMatter, createMatter, updateMatter, listCustodians, addCustodian } from "../api";
import type { Matter, Custodian } from "../types";

export function useMatters() {
  return useQuery({ queryKey: ["matters"], queryFn: () => listMatters().then((r) => r.data) });
}

export function useMatter(matterId: string | undefined) {
  return useQuery({
    queryKey: ["matter", matterId],
    queryFn: () => getMatter(matterId!).then((r) => r.data),
    enabled: !!matterId,
  });
}

export function useCreateMatter() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Matter>) => createMatter(data).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["matters"] }),
  });
}

export function useUpdateMatter(matterId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Matter>) => updateMatter(matterId, data).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["matters"] });
      qc.invalidateQueries({ queryKey: ["matter", matterId] });
    },
  });
}

export function useCustodians(matterId: string | undefined) {
  return useQuery({
    queryKey: ["custodians", matterId],
    queryFn: () => listCustodians(matterId!).then((r) => r.data),
    enabled: !!matterId,
  });
}

export function useAddCustodian(matterId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Custodian>) => addCustodian(matterId, data).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["custodians", matterId] }),
  });
}
