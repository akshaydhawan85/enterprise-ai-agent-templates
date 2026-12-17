import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getDocument, getDocumentText, getDocumentFamily, searchDocuments, uploadDocument, batchCode } from "../api";
import type { SearchRequest } from "../types";

export function useDocument(matterId: string | undefined, docId: string | undefined) {
  return useQuery({
    queryKey: ["document", matterId, docId],
    queryFn: () => getDocument(matterId!, docId!).then((r) => r.data),
    enabled: !!matterId && !!docId,
  });
}

export function useDocumentText(matterId: string | undefined, docId: string | undefined) {
  return useQuery({
    queryKey: ["document-text", matterId, docId],
    queryFn: () => getDocumentText(matterId!, docId!).then((r) => r.data),
    enabled: !!matterId && !!docId,
  });
}

export function useDocumentFamily(matterId: string | undefined, docId: string | undefined) {
  return useQuery({
    queryKey: ["document-family", matterId, docId],
    queryFn: () => getDocumentFamily(matterId!, docId!).then((r) => r.data),
    enabled: !!matterId && !!docId,
  });
}

export function useSearchDocuments(matterId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: SearchRequest) => searchDocuments(matterId, params).then((r) => r.data),
  });
}

export function useUploadDocument(matterId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ file, custodianId }: { file: File; custodianId?: string }) =>
      uploadDocument(matterId, file, custodianId).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents"] }),
  });
}

export function useBatchCode(matterId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: { document_ids: string[]; decision_type: string; code: string; issues?: string[] }) =>
      batchCode(matterId, data).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["documents"] });
      qc.invalidateQueries({ queryKey: ["review-queue"] });
    },
  });
}
