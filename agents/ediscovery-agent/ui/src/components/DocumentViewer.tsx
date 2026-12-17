import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getDocument, getDocumentText, getDecisions } from "../api";
import clsx from "clsx";

const CODE_COLORS: Record<string, string> = {
  relevant: "bg-green-100 text-green-800",
  not_relevant: "bg-gray-100 text-gray-600",
  further_review: "bg-yellow-100 text-yellow-800",
  hot: "bg-red-100 text-red-800",
  attorney_client: "bg-purple-100 text-purple-800",
  work_product: "bg-indigo-100 text-indigo-800",
};

export default function DocumentViewer() {
  const { matterId, docId } = useParams<{ matterId: string; docId: string }>();

  const { data: doc } = useQuery({
    queryKey: ["document", matterId, docId],
    queryFn: () => getDocument(matterId!, docId!).then((r) => r.data),
    enabled: !!matterId && !!docId,
  });

  const { data: textData } = useQuery({
    queryKey: ["document-text", matterId, docId],
    queryFn: () => getDocumentText(matterId!, docId!).then((r) => r.data),
    enabled: !!matterId && !!docId,
  });

  const { data: decisions } = useQuery({
    queryKey: ["decisions", matterId, docId],
    queryFn: () => getDecisions(matterId!, docId!).then((r) => r.data),
    enabled: !!matterId && !!docId,
  });

  if (!doc) return <p className="text-gray-500">Loading document...</p>;

  return (
    <div className="flex gap-6 h-full">
      {/* Document text */}
      <div className="flex-1 bg-white rounded-lg shadow p-6 overflow-y-auto">
        <h2 className="font-bold text-lg mb-1">{doc.file_name}</h2>
        {doc.email_subject && <p className="text-sm text-gray-600 mb-1">Subject: {doc.email_subject}</p>}
        {doc.email_from && <p className="text-xs text-gray-500">From: {doc.email_from}</p>}
        {doc.email_to && <p className="text-xs text-gray-500">To: {doc.email_to.join(", ")}</p>}
        <hr className="my-4" />
        <pre className="whitespace-pre-wrap text-sm font-mono leading-relaxed">
          {textData?.text || "[No extracted text]"}
        </pre>
      </div>

      {/* Coding panel */}
      <div className="w-80 space-y-4">
        {/* Status badges */}
        <div className="bg-white rounded-lg shadow p-4">
          <h3 className="font-semibold text-sm mb-3">Coding</h3>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between items-center">
              <span className="text-gray-500">Relevance</span>
              <span className={clsx("px-2 py-0.5 rounded", CODE_COLORS[doc.relevance_code ?? ""] ?? "bg-gray-50")}>
                {doc.relevance_code ?? "Unreviewed"}
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-gray-500">Privilege</span>
              <span className={clsx("px-2 py-0.5 rounded", CODE_COLORS[doc.privilege_code ?? ""] ?? "bg-gray-50")}>
                {doc.privilege_code ?? "Unreviewed"}
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-gray-500">Confidentiality</span>
              <span className="px-2 py-0.5 rounded bg-gray-50">{doc.confidentiality_code ?? "Unreviewed"}</span>
            </div>
            {doc.relevance_confidence != null && (
              <div className="flex justify-between items-center">
                <span className="text-gray-500">AI Confidence</span>
                <span>{(doc.relevance_confidence * 100).toFixed(0)}%</span>
              </div>
            )}
            {doc.is_hot_document && (
              <div className="bg-red-50 text-red-700 px-2 py-1 rounded text-center font-medium">HOT DOCUMENT</div>
            )}
          </div>
        </div>

        {/* Metadata */}
        <div className="bg-white rounded-lg shadow p-4">
          <h3 className="font-semibold text-sm mb-3">Metadata</h3>
          <dl className="space-y-1 text-xs">
            <div className="flex justify-between"><dt className="text-gray-500">Extension</dt><dd>{doc.file_extension}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-500">Size</dt><dd>{doc.file_size_bytes ? `${(doc.file_size_bytes / 1024).toFixed(1)} KB` : "N/A"}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-500">Pages</dt><dd>{doc.page_count ?? "N/A"}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-500">TAR Score</dt><dd>{doc.tar_score?.toFixed(3) ?? "N/A"}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-500">Bates</dt><dd>{doc.bates_begin ?? "N/A"}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-500">Duplicate</dt><dd>{doc.is_duplicate ? "Yes" : "No"}</dd></div>
          </dl>
        </div>

        {/* Issues */}
        {doc.relevance_issues.length > 0 && (
          <div className="bg-white rounded-lg shadow p-4">
            <h3 className="font-semibold text-sm mb-2">Relevant Issues</h3>
            <div className="flex flex-wrap gap-1">
              {doc.relevance_issues.map((issue) => (
                <span key={issue} className="bg-legal-100 text-legal-700 text-[10px] px-2 py-0.5 rounded">{issue}</span>
              ))}
            </div>
          </div>
        )}

        {/* Decision history */}
        {decisions && decisions.length > 0 && (
          <div className="bg-white rounded-lg shadow p-4">
            <h3 className="font-semibold text-sm mb-2">Decision History</h3>
            <div className="space-y-2">
              {decisions.map((d) => (
                <div key={d.id} className="text-xs border-l-2 border-navy-700 pl-2">
                  <p className="font-medium">{d.decision_type}: {d.code}</p>
                  {d.notes && <p className="text-gray-500">{d.notes}</p>}
                  <p className="text-gray-400">{new Date(d.created_at).toLocaleString()}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
