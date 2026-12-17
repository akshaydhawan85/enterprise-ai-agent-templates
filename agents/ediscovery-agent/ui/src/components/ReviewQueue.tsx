import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getReviewQueue, batchCode } from "../api";
import clsx from "clsx";

export default function ReviewQueue() {
  const { matterId } = useParams<{ matterId: string }>();
  const queryClient = useQueryClient();
  const [method, setMethod] = useState("tar");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [batchDecision, setBatchDecision] = useState({ type: "relevance", code: "relevant", issues: "" });

  const { data: queue, isLoading } = useQuery({
    queryKey: ["review-queue", matterId, method],
    queryFn: () => getReviewQueue(matterId!, 50, method).then((r) => r.data),
    enabled: !!matterId,
  });

  const batchMutation = useMutation({
    mutationFn: () =>
      batchCode(matterId!, {
        document_ids: Array.from(selected),
        decision_type: batchDecision.type,
        code: batchDecision.code,
        issues: batchDecision.issues ? batchDecision.issues.split(",").map((s) => s.trim()) : [],
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["review-queue"] });
      setSelected(new Set());
    },
  });

  const toggleSelect = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };

  const selectAll = () => {
    if (!queue) return;
    setSelected(new Set(queue.map((d: any) => d.document_id)));
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold">Review Queue</h2>
        <div className="flex gap-2">
          {["tar", "linear", "random"].map((m) => (
            <button
              key={m}
              onClick={() => setMethod(m)}
              className={clsx(
                "px-3 py-1 rounded text-xs font-medium uppercase",
                method === m ? "bg-navy-900 text-white" : "bg-gray-200"
              )}
            >
              {m}
            </button>
          ))}
        </div>
      </div>

      {/* Batch coding controls */}
      {selected.size > 0 && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 mb-4 flex items-center gap-3 text-sm">
          <span className="font-medium">{selected.size} selected</span>
          <select
            className="border rounded px-2 py-1 text-xs"
            value={batchDecision.type}
            onChange={(e) => setBatchDecision({ ...batchDecision, type: e.target.value })}
          >
            <option value="relevance">Relevance</option>
            <option value="privilege">Privilege</option>
            <option value="confidentiality">Confidentiality</option>
          </select>
          <select
            className="border rounded px-2 py-1 text-xs"
            value={batchDecision.code}
            onChange={(e) => setBatchDecision({ ...batchDecision, code: e.target.value })}
          >
            <option value="relevant">Relevant</option>
            <option value="not_relevant">Not Relevant</option>
            <option value="further_review">Further Review</option>
            <option value="hot">Hot</option>
          </select>
          <button
            onClick={() => batchMutation.mutate()}
            className="bg-navy-900 text-white px-3 py-1 rounded text-xs"
          >
            Apply
          </button>
        </div>
      )}

      {isLoading ? (
        <p className="text-gray-500">Loading queue...</p>
      ) : (
        <div className="bg-white rounded-lg shadow">
          <div className="flex items-center gap-2 p-3 border-b text-xs text-gray-500">
            <button onClick={selectAll} className="underline">Select All</button>
            <span className="ml-auto">{queue?.length ?? 0} documents in queue</span>
          </div>
          <ul className="divide-y">
            {(queue ?? []).map((item: any) => (
              <li key={item.document_id} className="flex items-center gap-3 p-3 hover:bg-gray-50">
                <input
                  type="checkbox"
                  checked={selected.has(item.document_id)}
                  onChange={() => toggleSelect(item.document_id)}
                />
                <Link
                  to={`/matters/${matterId}/documents/${item.document_id}`}
                  className="flex-1 min-w-0"
                >
                  <p className="text-sm font-medium truncate">{item.file_name}</p>
                  {item.email_subject && <p className="text-xs text-gray-500 truncate">{item.email_subject}</p>}
                  <p className="text-xs text-gray-400 line-clamp-1">{item.text_preview}</p>
                </Link>
                {item.tar_score != null && (
                  <span className="text-xs bg-blue-50 text-blue-700 px-2 py-0.5 rounded">
                    TAR: {item.tar_score.toFixed(3)}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
