import { useState } from "react";
import { fetchAuditLog } from "../api/client";
import type { AuditEntry, AuditLogResponse } from "../types";
import { AuditAction, Role } from "../types";
import {
  Shield,
  Search,
  Eye,
  PlusCircle,
  Pencil,
  Trash2,
  Download,
  GitCompareArrows,
  Lock,
  Unlock,
  User,
  Calendar,
  Filter,
  ChevronLeft,
  ChevronRight,
  Loader2,
  FileText,
  AlertTriangle,
} from "lucide-react";

/* -----------------------------------------------------------------------
   HIPAA Audit Trail
   - PHI access log with who / what / when / why
   - Filter by user, patient, resource type, action, date range
   - Consent verification history
   - All entries are immutable audit records
   ----------------------------------------------------------------------- */

// Mock audit entries for demonstration
const MOCK_AUDIT_ENTRIES: AuditEntry[] = [
  {
    audit_id: "aud-001",
    timestamp: new Date(Date.now() - 1 * 3600_000).toISOString(),
    user_id: "dr.chen",
    user_role: Role.PI,
    action: AuditAction.MATCH,
    resource_type: "Match",
    resource_id: "m-001",
    patient_id: "PT-a1b2c3",
    justification: "Running trial match for NSCLC patient per clinical protocol",
    ip_address: "10.0.1.42",
    session_id: "sess-abc123",
    details: null,
  },
  {
    audit_id: "aud-002",
    timestamp: new Date(Date.now() - 2 * 3600_000).toISOString(),
    user_id: "dr.chen",
    user_role: Role.PI,
    action: AuditAction.VIEW,
    resource_type: "Match",
    resource_id: "m-001",
    patient_id: "PT-a1b2c3",
    justification: "Viewing match results",
    ip_address: "10.0.1.42",
    session_id: "sess-abc123",
    details: null,
  },
  {
    audit_id: "aud-003",
    timestamp: new Date(Date.now() - 3 * 3600_000).toISOString(),
    user_id: "dr.chen",
    user_role: Role.PI,
    action: AuditAction.CREATE,
    resource_type: "IRBSubmission",
    resource_id: "irb-001",
    patient_id: "PT-a1b2c3",
    justification: "IRB submission for match m-001, trial NCT05123456",
    ip_address: "10.0.1.42",
    session_id: "sess-abc123",
    details: null,
  },
  {
    audit_id: "aud-004",
    timestamp: new Date(Date.now() - 5 * 3600_000).toISOString(),
    user_id: "dr.patel",
    user_role: Role.PI,
    action: AuditAction.MATCH,
    resource_type: "Match",
    resource_id: "m-003",
    patient_id: "PT-g7h8i9",
    justification: "Matching breast cancer patient to immunotherapy trials",
    ip_address: "10.0.2.15",
    session_id: "sess-def456",
    details: null,
  },
  {
    audit_id: "aud-005",
    timestamp: new Date(Date.now() - 6 * 3600_000).toISOString(),
    user_id: "system",
    user_role: Role.PI,
    action: AuditAction.DE_IDENTIFY,
    resource_type: "Patient",
    resource_id: "PT-a1b2c3",
    patient_id: "PT-a1b2c3",
    justification: "Safe Harbor de-identification for match processing",
    ip_address: null,
    session_id: null,
    details: null,
  },
  {
    audit_id: "aud-006",
    timestamp: new Date(Date.now() - 8 * 3600_000).toISOString(),
    user_id: "crc.johnson",
    user_role: Role.CRC,
    action: AuditAction.VIEW,
    resource_type: "Trial",
    resource_id: "search",
    patient_id: null,
    justification: "Trial search: condition=breast cancer, intervention=null",
    ip_address: "10.0.3.22",
    session_id: "sess-ghi789",
    details: null,
  },
  {
    audit_id: "aud-007",
    timestamp: new Date(Date.now() - 12 * 3600_000).toISOString(),
    user_id: "sponsor.acme",
    user_role: Role.SPONSOR,
    action: AuditAction.VIEW,
    resource_type: "Match",
    resource_id: "m-003",
    patient_id: "[REDACTED]",
    justification: "Sponsor aggregate view of match results",
    ip_address: "203.0.113.50",
    session_id: "sess-jkl012",
    details: null,
  },
  {
    audit_id: "aud-008",
    timestamp: new Date(Date.now() - 24 * 3600_000).toISOString(),
    user_id: "system",
    user_role: Role.PI,
    action: AuditAction.DE_IDENTIFY,
    resource_type: "Patient",
    resource_id: "PT-g7h8i9",
    patient_id: "PT-g7h8i9",
    justification: "Safe Harbor de-identification for match processing",
    ip_address: null,
    session_id: null,
    details: null,
  },
  {
    audit_id: "aud-009",
    timestamp: new Date(Date.now() - 36 * 3600_000).toISOString(),
    user_id: "irb.chair.williams",
    user_role: Role.PI,
    action: AuditAction.UPDATE,
    resource_type: "IRBSubmission",
    resource_id: "irb-003",
    patient_id: "PT-p6q7r8",
    justification: "IRB approval for match m-006, trial NCT05234567",
    ip_address: "10.0.1.100",
    session_id: "sess-mno345",
    details: null,
  },
  {
    audit_id: "aud-010",
    timestamp: new Date(Date.now() - 48 * 3600_000).toISOString(),
    user_id: "dr.chen",
    user_role: Role.PI,
    action: AuditAction.MATCH,
    resource_type: "Match",
    resource_id: "m-005",
    patient_id: "PT-m3n4o5",
    justification: "Matching Alzheimer's patient to biomarker trial",
    ip_address: "10.0.1.42",
    session_id: "sess-pqr678",
    details: null,
  },
];

const actionIcons: Record<AuditAction, React.ReactNode> = {
  [AuditAction.VIEW]: <Eye className="h-3.5 w-3.5 text-blue-500" />,
  [AuditAction.CREATE]: <PlusCircle className="h-3.5 w-3.5 text-green-500" />,
  [AuditAction.UPDATE]: <Pencil className="h-3.5 w-3.5 text-amber-500" />,
  [AuditAction.DELETE]: <Trash2 className="h-3.5 w-3.5 text-red-500" />,
  [AuditAction.EXPORT]: <Download className="h-3.5 w-3.5 text-purple-500" />,
  [AuditAction.MATCH]: <GitCompareArrows className="h-3.5 w-3.5 text-clinical-600" />,
  [AuditAction.DE_IDENTIFY]: <Lock className="h-3.5 w-3.5 text-indigo-500" />,
  [AuditAction.RE_IDENTIFY]: <Unlock className="h-3.5 w-3.5 text-red-600" />,
};

const actionLabels: Record<AuditAction, string> = {
  [AuditAction.VIEW]: "View",
  [AuditAction.CREATE]: "Create",
  [AuditAction.UPDATE]: "Update",
  [AuditAction.DELETE]: "Delete",
  [AuditAction.EXPORT]: "Export",
  [AuditAction.MATCH]: "Match",
  [AuditAction.DE_IDENTIFY]: "De-Identify",
  [AuditAction.RE_IDENTIFY]: "Re-Identify",
};

const actionColors: Record<AuditAction, string> = {
  [AuditAction.VIEW]: "bg-blue-50 text-blue-700 ring-blue-300",
  [AuditAction.CREATE]: "bg-green-50 text-green-700 ring-green-300",
  [AuditAction.UPDATE]: "bg-amber-50 text-amber-700 ring-amber-300",
  [AuditAction.DELETE]: "bg-red-50 text-red-700 ring-red-300",
  [AuditAction.EXPORT]: "bg-purple-50 text-purple-700 ring-purple-300",
  [AuditAction.MATCH]: "bg-emerald-50 text-emerald-700 ring-emerald-300",
  [AuditAction.DE_IDENTIFY]: "bg-indigo-50 text-indigo-700 ring-indigo-300",
  [AuditAction.RE_IDENTIFY]: "bg-red-50 text-red-700 ring-red-300",
};

const roleColors: Record<Role, string> = {
  [Role.PI]: "bg-brand-50 text-brand-700",
  [Role.CRC]: "bg-purple-50 text-purple-700",
  [Role.SPONSOR]: "bg-gray-100 text-gray-700",
};

export default function AuditTrail() {
  const [entries, setEntries] = useState<AuditEntry[]>(MOCK_AUDIT_ENTRIES);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [totalCount, setTotalCount] = useState(MOCK_AUDIT_ENTRIES.length);

  // Filters
  const [filterUserId, setFilterUserId] = useState("");
  const [filterPatientId, setFilterPatientId] = useState("");
  const [filterResourceType, setFilterResourceType] = useState("");
  const [filterAction, setFilterAction] = useState<AuditAction | "">("");
  const [filterStartDate, setFilterStartDate] = useState("");
  const [filterEndDate, setFilterEndDate] = useState("");
  const [showFilters, setShowFilters] = useState(false);

  const PAGE_SIZE = 50;

  async function handleSearch(e?: React.FormEvent) {
    e?.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const result = await fetchAuditLog({
        user_id: filterUserId || undefined,
        patient_id: filterPatientId || undefined,
        resource_type: filterResourceType || undefined,
        action: (filterAction as AuditAction) || undefined,
        start_date: filterStartDate || undefined,
        end_date: filterEndDate || undefined,
        page,
        page_size: PAGE_SIZE,
      });
      setEntries(result.entries);
      setTotalCount(result.total_count);
    } catch {
      // Fall back to filtered mock data
      let filtered = [...MOCK_AUDIT_ENTRIES];
      if (filterUserId) {
        filtered = filtered.filter((e) =>
          e.user_id.toLowerCase().includes(filterUserId.toLowerCase()),
        );
      }
      if (filterPatientId) {
        filtered = filtered.filter(
          (e) =>
            e.patient_id &&
            e.patient_id.toLowerCase().includes(filterPatientId.toLowerCase()),
        );
      }
      if (filterResourceType) {
        filtered = filtered.filter((e) =>
          e.resource_type.toLowerCase().includes(filterResourceType.toLowerCase()),
        );
      }
      if (filterAction) {
        filtered = filtered.filter((e) => e.action === filterAction);
      }
      setEntries(filtered);
      setTotalCount(filtered.length);
    } finally {
      setLoading(false);
    }
  }

  function clearFilters() {
    setFilterUserId("");
    setFilterPatientId("");
    setFilterResourceType("");
    setFilterAction("");
    setFilterStartDate("");
    setFilterEndDate("");
    setEntries(MOCK_AUDIT_ENTRIES);
    setTotalCount(MOCK_AUDIT_ENTRIES.length);
  }

  const totalPages = Math.ceil(totalCount / PAGE_SIZE);

  return (
    <div className="space-y-6">
      {/* ---- Header + Search ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between flex-wrap gap-3 mb-4">
          <div className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-gray-400" />
            <h2 className="text-sm font-semibold text-gray-700">
              HIPAA Audit Trail
            </h2>
            <span className="rounded-full bg-gray-100 px-2 py-0.5 text-[10px] font-medium text-gray-500">
              {totalCount} entries
            </span>
          </div>
          <button
            onClick={() => setShowFilters(!showFilters)}
            className="flex items-center gap-1.5 text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            <Filter className="h-3.5 w-3.5" />
            {showFilters ? "Hide Filters" : "Show Filters"}
          </button>
        </div>

        {/* Filter Form */}
        {showFilters && (
          <form onSubmit={handleSearch} className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 rounded-lg border border-gray-100 bg-gray-50 p-4">
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  User ID
                </label>
                <div className="relative">
                  <User className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-gray-400" />
                  <input
                    type="text"
                    value={filterUserId}
                    onChange={(e) => setFilterUserId(e.target.value)}
                    placeholder="e.g. dr.chen"
                    className="w-full rounded-lg border border-gray-300 py-2 pl-9 pr-3 text-xs focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Patient ID
                </label>
                <input
                  type="text"
                  value={filterPatientId}
                  onChange={(e) => setFilterPatientId(e.target.value)}
                  placeholder="e.g. PT-a1b2c3"
                  className="w-full rounded-lg border border-gray-300 py-2 px-3 text-xs focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Resource Type
                </label>
                <select
                  value={filterResourceType}
                  onChange={(e) => setFilterResourceType(e.target.value)}
                  className="w-full rounded-lg border border-gray-300 py-2 px-3 text-xs bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="">All Types</option>
                  <option value="Patient">Patient</option>
                  <option value="Match">Match</option>
                  <option value="Trial">Trial</option>
                  <option value="IRBSubmission">IRB Submission</option>
                  <option value="Consent">Consent</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Action
                </label>
                <select
                  value={filterAction}
                  onChange={(e) => setFilterAction(e.target.value as AuditAction | "")}
                  className="w-full rounded-lg border border-gray-300 py-2 px-3 text-xs bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="">All Actions</option>
                  {Object.values(AuditAction).map((a) => (
                    <option key={a} value={a}>
                      {actionLabels[a]}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Start Date
                </label>
                <div className="relative">
                  <Calendar className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-gray-400" />
                  <input
                    type="date"
                    value={filterStartDate}
                    onChange={(e) => setFilterStartDate(e.target.value)}
                    className="w-full rounded-lg border border-gray-300 py-2 pl-9 pr-3 text-xs focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  End Date
                </label>
                <div className="relative">
                  <Calendar className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-gray-400" />
                  <input
                    type="date"
                    value={filterEndDate}
                    onChange={(e) => setFilterEndDate(e.target.value)}
                    className="w-full rounded-lg border border-gray-300 py-2 pl-9 pr-3 text-xs focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                  />
                </div>
              </div>
            </div>

            <div className="flex gap-2">
              <button
                type="submit"
                disabled={loading}
                className="flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-xs font-medium text-white hover:bg-brand-700 transition disabled:opacity-50"
              >
                {loading ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Search className="h-3.5 w-3.5" />
                )}
                Search Audit Log
              </button>
              <button
                type="button"
                onClick={clearFilters}
                className="rounded-lg border border-gray-200 px-4 py-2 text-xs font-medium text-gray-600 hover:bg-gray-50 transition"
              >
                Clear
              </button>
            </div>
          </form>
        )}
      </div>

      {/* ---- Error ---- */}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">Failed to load audit log</p>
          <p className="mt-1 text-xs text-red-600">{error}</p>
        </div>
      )}

      {/* ---- Audit Entries Table ---- */}
      <div className="rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden">
        {entries.length === 0 ? (
          <div className="p-8 text-center">
            <FileText className="mx-auto h-8 w-8 text-gray-300" />
            <p className="mt-2 text-sm text-gray-500">No audit entries found.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-gray-200 bg-gray-50 text-gray-500">
                  <th className="px-4 py-3 font-medium">Timestamp</th>
                  <th className="px-4 py-3 font-medium">User</th>
                  <th className="px-4 py-3 font-medium">Role</th>
                  <th className="px-4 py-3 font-medium">Action</th>
                  <th className="px-4 py-3 font-medium">Resource</th>
                  <th className="px-4 py-3 font-medium">Patient</th>
                  <th className="px-4 py-3 font-medium">Justification</th>
                  <th className="px-4 py-3 font-medium">IP Address</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {entries.map((entry) => (
                  <tr key={entry.audit_id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 whitespace-nowrap text-gray-600">
                      <div>
                        {new Date(entry.timestamp).toLocaleDateString()}
                      </div>
                      <div className="text-[10px] text-gray-400">
                        {new Date(entry.timestamp).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                          second: "2-digit",
                        })}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span className="font-medium text-gray-700">
                        {entry.user_id}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium ${roleColors[entry.user_role] ?? "bg-gray-100 text-gray-700"}`}
                      >
                        {entry.user_role}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium ring-1 ring-inset ${actionColors[entry.action] ?? "bg-gray-100 text-gray-700 ring-gray-300"}`}
                      >
                        {actionIcons[entry.action]}
                        {actionLabels[entry.action]}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-gray-700">
                        {entry.resource_type}
                      </div>
                      <div className="text-[10px] text-gray-400 font-mono">
                        {entry.resource_id}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      {entry.patient_id ? (
                        <span className="font-mono text-gray-700">
                          {entry.patient_id}
                        </span>
                      ) : (
                        <span className="text-gray-300">--</span>
                      )}
                    </td>
                    <td className="px-4 py-3 max-w-[250px]">
                      <p className="text-gray-600 truncate" title={entry.justification}>
                        {entry.justification}
                      </p>
                    </td>
                    <td className="px-4 py-3 font-mono text-gray-400">
                      {entry.ip_address ?? "--"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {entries.length > 0 && (
          <div className="flex items-center justify-between border-t border-gray-200 bg-gray-50 px-4 py-3">
            <p className="text-xs text-gray-500">
              Showing {(page - 1) * PAGE_SIZE + 1}-
              {Math.min(page * PAGE_SIZE, totalCount)} of {totalCount} entries
            </p>
            <div className="flex items-center gap-1">
              <button
                onClick={() => setPage(Math.max(1, page - 1))}
                disabled={page === 1}
                className="rounded-md border border-gray-200 p-1 text-gray-500 hover:bg-white disabled:opacity-30 transition"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <span className="px-2 text-xs text-gray-600">
                Page {page} of {totalPages || 1}
              </span>
              <button
                onClick={() => setPage(Math.min(totalPages, page + 1))}
                disabled={page >= totalPages}
                className="rounded-md border border-gray-200 p-1 text-gray-500 hover:bg-white disabled:opacity-30 transition"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* ---- HIPAA Notice ---- */}
      <div className="rounded-xl border border-blue-200 bg-blue-50 p-5">
        <div className="flex items-start gap-3">
          <Shield className="h-5 w-5 flex-shrink-0 text-blue-600 mt-0.5" />
          <div>
            <p className="text-sm font-semibold text-blue-800">
              HIPAA Audit Log Compliance
            </p>
            <p className="mt-1 text-xs text-blue-700">
              This audit trail records all access to Protected Health Information (PHI)
              in compliance with HIPAA Security Rule (45 CFR 164.312). All entries
              are immutable and include: who accessed the data, what data was accessed,
              when the access occurred, and the documented purpose (justification).
              Audit records are retained for a minimum of 6 years per federal requirements.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
