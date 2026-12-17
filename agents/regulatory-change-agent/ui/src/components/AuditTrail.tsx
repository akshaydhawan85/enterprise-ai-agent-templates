import { useState } from "react";
import { fetchAuditTrail, verifyAuditChain } from "../api/client";
import type { AuditEntryOut, AuditVerifyResponse } from "../types";
import {
  ShieldCheck,
  ShieldAlert,
  Loader2,
  Search,
  ArrowRight,
  FileText,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Hash-chained audit trail viewer.
   - Verify entire audit chain integrity with one click
   - Look up audit trail by entity type + entity ID
   - Timeline view of entries with hash display
   - Hash chain visualization for entity lookups
   ----------------------------------------------------------------------- */

export default function AuditTrail() {
  // Lookup form
  const [entityType, setEntityType] = useState("assessment");
  const [entityId, setEntityId] = useState("");
  const [entries, setEntries] = useState<AuditEntryOut[]>([]);
  const [looked, setLooked] = useState(false);
  const [loadingLookup, setLoadingLookup] = useState(false);
  const [lookupError, setLookupError] = useState<string | null>(null);

  // Verify
  const [verifyResult, setVerifyResult] =
    useState<AuditVerifyResponse | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [verifyError, setVerifyError] = useState<string | null>(null);

  async function handleLookup(e: React.FormEvent) {
    e.preventDefault();
    if (!entityId.trim()) {
      setLookupError("Entity ID is required.");
      return;
    }

    setLookupError(null);
    setLoadingLookup(true);
    setLooked(true);

    try {
      const data = await fetchAuditTrail(entityType, entityId.trim());
      setEntries(data);
    } catch (err: unknown) {
      if (typeof err === "object" && err !== null && "response" in err) {
        const axErr = err as { response?: { data?: { detail?: string } } };
        setLookupError(
          axErr.response?.data?.detail ?? "Failed to fetch audit trail.",
        );
      } else {
        setLookupError("Network error.");
      }
      setEntries([]);
    } finally {
      setLoadingLookup(false);
    }
  }

  async function handleVerify() {
    setVerifyError(null);
    setVerifyResult(null);
    setVerifying(true);

    try {
      const data = await verifyAuditChain();
      setVerifyResult(data);
    } catch (err: unknown) {
      setVerifyError(
        err instanceof Error ? err.message : "Verification failed",
      );
    } finally {
      setVerifying(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* ---- Chain Verification Card ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold text-gray-700">
              Hash Chain Integrity
            </h2>
            <p className="mt-1 text-xs text-gray-400">
              Verify that no audit entries have been tampered with. The system
              uses a SHA-256 hash chain where each entry is linked to the
              previous.
            </p>
          </div>
          <button
            onClick={handleVerify}
            disabled={verifying}
            className="inline-flex flex-shrink-0 items-center gap-2 rounded-lg bg-brand-600 px-5 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {verifying ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <ShieldCheck className="h-4 w-4" />
            )}
            Verify Chain
          </button>
        </div>

        {verifyError && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3">
            <p className="text-sm text-red-700">{verifyError}</p>
          </div>
        )}

        {verifyResult && (
          <div
            className={`mt-4 rounded-lg border px-4 py-4 ${
              verifyResult.valid
                ? "border-green-200 bg-green-50"
                : "border-red-200 bg-red-50"
            }`}
          >
            <div className="flex items-center gap-3">
              {verifyResult.valid ? (
                <>
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-green-100">
                    <ShieldCheck className="h-5 w-5 text-green-600" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-green-800">
                      Chain Verified
                    </p>
                    <p className="text-xs text-green-600">
                      All audit entries are intact. No tampering detected.
                    </p>
                  </div>
                </>
              ) : (
                <>
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-red-100">
                    <ShieldAlert className="h-5 w-5 text-red-600" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-red-800">
                      Chain Integrity Failure
                    </p>
                    <p className="text-xs text-red-600">
                      {verifyResult.errors.length} error
                      {verifyResult.errors.length !== 1 ? "s" : ""} detected
                    </p>
                  </div>
                </>
              )}
            </div>

            {verifyResult.errors.length > 0 && (
              <div className="mt-3 space-y-1.5">
                {verifyResult.errors.map((err, i) => (
                  <p
                    key={i}
                    className="rounded bg-red-100 px-3 py-1.5 text-xs font-mono text-red-700"
                  >
                    {err}
                  </p>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* ---- Entity Lookup ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <h2 className="text-sm font-semibold text-gray-700">
          Entity Audit Lookup
        </h2>
        <p className="mt-1 text-xs text-gray-400">
          View the complete audit history for a specific entity.
        </p>

        <form
          onSubmit={handleLookup}
          className="mt-4 flex flex-wrap items-end gap-3"
        >
          <div>
            <label className="block text-xs font-medium text-gray-600">
              Entity Type
            </label>
            <select
              value={entityType}
              onChange={(e) => setEntityType(e.target.value)}
              className="mt-1 block rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            >
              <option value="assessment">Assessment</option>
              <option value="regulation">Regulation</option>
              <option value="action_item">Action Item</option>
            </select>
          </div>
          <div className="min-w-[300px] flex-1">
            <label className="block text-xs font-medium text-gray-600">
              Entity ID (UUID)
            </label>
            <input
              type="text"
              value={entityId}
              onChange={(e) => setEntityId(e.target.value)}
              placeholder="e.g., 550e8400-e29b-41d4-a716-446655440000"
              className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 font-mono text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            />
          </div>
          <button
            type="submit"
            disabled={loadingLookup}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-5 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loadingLookup ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Search className="h-4 w-4" />
            )}
            Lookup
          </button>
        </form>

        {lookupError && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2">
            <p className="text-xs text-red-700">{lookupError}</p>
          </div>
        )}
      </div>

      {/* ---- Timeline Results ---- */}
      {looked && !loadingLookup && (
        <div className="rounded-xl border border-gray-200 bg-white shadow-sm">
          <div className="border-b border-gray-200 px-5 py-3">
            <p className="text-xs text-gray-500">
              {entries.length} audit entr
              {entries.length !== 1 ? "ies" : "y"} for{" "}
              <code className="rounded bg-gray-100 px-1 py-0.5 font-mono text-gray-700">
                {entityType}/{entityId.slice(0, 8)}...
              </code>
            </p>
          </div>

          {entries.length === 0 ? (
            <div className="p-12 text-center">
              <FileText className="mx-auto h-12 w-12 text-gray-300" />
              <p className="mt-4 text-sm text-gray-500">
                No audit entries found for this entity.
              </p>
            </div>
          ) : (
            <>
              {/* Timeline view */}
              <div className="p-5">
                <div className="space-y-4">
                  {entries.map((entry, idx) => (
                    <div
                      key={entry.id}
                      className="relative border-l-2 border-gray-200 pl-6"
                    >
                      <div className="absolute -left-[5px] top-1 h-2.5 w-2.5 rounded-full bg-brand-500" />
                      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
                        <span className="rounded bg-gray-100 px-2 py-0.5 font-mono text-xs font-medium text-gray-700">
                          {entry.action}
                        </span>
                        <span className="text-xs text-gray-600">
                          by {entry.actor}
                        </span>
                        <span className="text-xs text-gray-400">
                          {new Date(entry.timestamp).toLocaleString()}
                        </span>
                      </div>
                      <div className="mt-1 flex gap-4 text-[10px] font-mono text-gray-400">
                        <span title={entry.current_hash}>
                          Hash: {entry.current_hash.slice(0, 16)}...
                        </span>
                        {entry.previous_hash ? (
                          <span title={entry.previous_hash}>
                            Prev: {entry.previous_hash.slice(0, 16)}...
                          </span>
                        ) : (
                          idx === 0 && (
                            <span className="italic">genesis block</span>
                          )
                        )}
                      </div>
                      {entry.details && (
                        <p
                          className="mt-1 max-w-lg truncate text-xs text-gray-500"
                          title={JSON.stringify(entry.details)}
                        >
                          {JSON.stringify(entry.details)}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Hash chain visualization */}
              {entries.length > 1 && (
                <div className="border-t border-gray-200 px-5 py-4">
                  <p className="text-[10px] font-medium uppercase tracking-wider text-gray-400">
                    Hash Chain
                  </p>
                  <div className="mt-2 flex items-center gap-1 overflow-x-auto pb-2">
                    {entries.map((entry, idx) => (
                      <div key={entry.id} className="flex items-center">
                        <div className="flex flex-col items-center">
                          <div
                            className={`rounded-lg px-2 py-1 text-[10px] font-mono ${
                              idx === 0
                                ? "bg-brand-100 text-brand-700"
                                : "bg-gray-100 text-gray-600"
                            }`}
                            title={entry.current_hash}
                          >
                            {entry.current_hash.slice(0, 8)}
                          </div>
                          <span className="mt-0.5 text-[9px] text-gray-400">
                            {entry.action}
                          </span>
                        </div>
                        {idx < entries.length - 1 && (
                          <ArrowRight className="mx-1 h-3.5 w-3.5 flex-shrink-0 text-gray-300" />
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
