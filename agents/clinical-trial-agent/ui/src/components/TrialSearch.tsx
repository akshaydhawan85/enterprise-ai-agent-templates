import { useState } from "react";
import { searchTrials } from "../api/client";
import type { Trial, TrialSearchParams } from "../types";
import { TrialStatus, TrialPhase } from "../types";
import { TrialStatusBadge, TrialPhaseBadge } from "./StatusBadge";
import {
  Search,
  FlaskConical,
  MapPin,
  Calendar,
  Users,
  Building2,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Loader2,
  Filter,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Trial Search
   - Search ClinicalTrials.gov by condition, phase, status, location
   - Results displayed as cards with eligibility criteria preview
   - Links to ClinicalTrials.gov for full details
   ----------------------------------------------------------------------- */

export default function TrialSearch() {
  const [params, setParams] = useState<TrialSearchParams>({
    condition: "",
    intervention: "",
    status: TrialStatus.RECRUITING,
    location_state: "",
    phase: undefined,
    page_size: 20,
  });
  const [trials, setTrials] = useState<Trial[]>([]);
  const [totalCount, setTotalCount] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searched, setSearched] = useState(false);
  const [expandedTrial, setExpandedTrial] = useState<string | null>(null);
  const [showFilters, setShowFilters] = useState(false);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    setSearched(true);

    try {
      const res = await searchTrials(params);
      setTrials(res.trials);
      setTotalCount(res.total_count);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to search trials";
      setError(msg);
      setTrials([]);
    } finally {
      setLoading(false);
    }
  }

  const US_STATES = [
    "", "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
  ];

  return (
    <div className="space-y-6">
      {/* ---- Search Form ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <FlaskConical className="h-5 w-5 text-gray-400" />
          <h2 className="text-sm font-semibold text-gray-700">
            Search ClinicalTrials.gov
          </h2>
        </div>

        <form onSubmit={handleSearch} className="space-y-4">
          {/* Primary search fields */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-gray-600 mb-1">
                Condition
              </label>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  value={params.condition ?? ""}
                  onChange={(e) => setParams({ ...params, condition: e.target.value })}
                  placeholder="e.g. breast cancer, diabetes, NSCLC..."
                  className="w-full rounded-lg border border-gray-300 py-2.5 pl-10 pr-4 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-600 mb-1">
                Intervention / Drug
              </label>
              <input
                type="text"
                value={params.intervention ?? ""}
                onChange={(e) => setParams({ ...params, intervention: e.target.value })}
                placeholder="e.g. pembrolizumab, surgery..."
                className="w-full rounded-lg border border-gray-300 py-2.5 px-4 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
              />
            </div>
          </div>

          {/* Advanced Filters Toggle */}
          <button
            type="button"
            onClick={() => setShowFilters(!showFilters)}
            className="flex items-center gap-1.5 text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            <Filter className="h-3.5 w-3.5" />
            {showFilters ? "Hide Filters" : "Show Advanced Filters"}
            {showFilters ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          </button>

          {/* Advanced filter fields */}
          {showFilters && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 rounded-lg border border-gray-100 bg-gray-50 p-4">
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Trial Status
                </label>
                <select
                  value={params.status ?? ""}
                  onChange={(e) =>
                    setParams({
                      ...params,
                      status: e.target.value ? (e.target.value as TrialStatus) : undefined,
                    })
                  }
                  className="w-full rounded-lg border border-gray-300 py-2 px-3 text-sm bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="">All Statuses</option>
                  {Object.values(TrialStatus).map((s) => (
                    <option key={s} value={s}>
                      {s.replace(/_/g, " ")}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Phase
                </label>
                <select
                  value={params.phase ?? ""}
                  onChange={(e) =>
                    setParams({
                      ...params,
                      phase: e.target.value ? (e.target.value as TrialPhase) : undefined,
                    })
                  }
                  className="w-full rounded-lg border border-gray-300 py-2 px-3 text-sm bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="">All Phases</option>
                  {Object.values(TrialPhase).map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Location (US State)
                </label>
                <select
                  value={params.location_state ?? ""}
                  onChange={(e) =>
                    setParams({ ...params, location_state: e.target.value || undefined })
                  }
                  className="w-full rounded-lg border border-gray-300 py-2 px-3 text-sm bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="">Any Location</option>
                  {US_STATES.filter(Boolean).map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          )}

          <div className="flex items-center gap-3">
            <button
              type="submit"
              disabled={loading}
              className="flex items-center gap-2 rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-brand-700 disabled:opacity-50"
            >
              {loading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Search className="h-4 w-4" />
              )}
              Search Trials
            </button>
            {searched && totalCount !== null && (
              <span className="text-xs text-gray-500">
                {totalCount.toLocaleString()} total results
              </span>
            )}
          </div>
        </form>
      </div>

      {/* ---- Error ---- */}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">Search failed</p>
          <p className="mt-1 text-xs text-red-600">{error}</p>
        </div>
      )}

      {/* ---- Results ---- */}
      {searched && !loading && !error && (
        <div className="space-y-4">
          {trials.length === 0 ? (
            <div className="rounded-xl border border-gray-200 bg-white p-8 text-center shadow-sm">
              <FlaskConical className="mx-auto h-8 w-8 text-gray-300" />
              <p className="mt-2 text-sm text-gray-500">
                No trials match your search criteria. Try broadening your search.
              </p>
            </div>
          ) : (
            trials.map((trial) => (
              <div
                key={trial.nct_id}
                className="rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden"
              >
                {/* Trial Header */}
                <div className="p-5">
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs font-bold text-brand-600">
                          {trial.nct_id}
                        </span>
                        <TrialPhaseBadge phase={trial.phase} />
                        <TrialStatusBadge status={trial.status} />
                      </div>
                      <h3 className="mt-1.5 text-sm font-semibold text-gray-900 leading-snug">
                        {trial.title}
                      </h3>
                      {trial.brief_summary && (
                        <p className="mt-2 text-xs text-gray-500 line-clamp-2">
                          {trial.brief_summary}
                        </p>
                      )}
                    </div>
                    {trial.url && (
                      <a
                        href={trial.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex-shrink-0 rounded-lg border border-gray-200 p-2 text-gray-400 hover:text-brand-600 hover:border-brand-300 transition"
                      >
                        <ExternalLink className="h-4 w-4" />
                      </a>
                    )}
                  </div>

                  {/* Meta info row */}
                  <div className="mt-3 flex flex-wrap gap-4 text-xs text-gray-500">
                    {trial.sponsor && (
                      <span className="flex items-center gap-1">
                        <Building2 className="h-3 w-3" />
                        {trial.sponsor}
                      </span>
                    )}
                    {trial.enrollment !== null && (
                      <span className="flex items-center gap-1">
                        <Users className="h-3 w-3" />
                        {trial.enrollment} participants
                      </span>
                    )}
                    {trial.start_date && (
                      <span className="flex items-center gap-1">
                        <Calendar className="h-3 w-3" />
                        Start: {trial.start_date}
                      </span>
                    )}
                    {trial.locations.length > 0 && (
                      <span className="flex items-center gap-1">
                        <MapPin className="h-3 w-3" />
                        {trial.locations.length} location{trial.locations.length !== 1 ? "s" : ""}
                      </span>
                    )}
                  </div>

                  {/* Conditions and Interventions tags */}
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {trial.conditions.map((c, i) => (
                      <span
                        key={i}
                        className="rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-medium text-red-700"
                      >
                        {c}
                      </span>
                    ))}
                    {trial.interventions.map((int, i) => (
                      <span
                        key={i}
                        className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-medium text-blue-700"
                      >
                        {int}
                      </span>
                    ))}
                  </div>

                  {/* Expand/Collapse toggle */}
                  <button
                    onClick={() =>
                      setExpandedTrial(
                        expandedTrial === trial.nct_id ? null : trial.nct_id,
                      )
                    }
                    className="mt-3 flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
                  >
                    {expandedTrial === trial.nct_id ? (
                      <>
                        <ChevronUp className="h-3.5 w-3.5" />
                        Hide eligibility criteria
                      </>
                    ) : (
                      <>
                        <ChevronDown className="h-3.5 w-3.5" />
                        Show eligibility criteria
                      </>
                    )}
                  </button>
                </div>

                {/* Expanded Eligibility Criteria */}
                {expandedTrial === trial.nct_id && (
                  <div className="border-t border-gray-100 bg-gray-50 p-5">
                    {trial.eligibility_criteria.length > 0 ? (
                      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                        {/* Inclusion */}
                        <div>
                          <h4 className="text-xs font-semibold text-green-700 mb-2">
                            Inclusion Criteria
                          </h4>
                          <ul className="space-y-1.5">
                            {trial.eligibility_criteria
                              .filter((c) => c.category === "inclusion")
                              .map((c) => (
                                <li
                                  key={c.criterion_id}
                                  className="flex items-start gap-1.5 text-xs text-gray-700"
                                >
                                  <span className="mt-1 h-1.5 w-1.5 rounded-full bg-green-400 flex-shrink-0" />
                                  {c.description}
                                </li>
                              ))}
                          </ul>
                        </div>
                        {/* Exclusion */}
                        <div>
                          <h4 className="text-xs font-semibold text-red-700 mb-2">
                            Exclusion Criteria
                          </h4>
                          <ul className="space-y-1.5">
                            {trial.eligibility_criteria
                              .filter((c) => c.category === "exclusion")
                              .map((c) => (
                                <li
                                  key={c.criterion_id}
                                  className="flex items-start gap-1.5 text-xs text-gray-700"
                                >
                                  <span className="mt-1 h-1.5 w-1.5 rounded-full bg-red-400 flex-shrink-0" />
                                  {c.description}
                                </li>
                              ))}
                          </ul>
                        </div>
                      </div>
                    ) : trial.eligibility_criteria_text ? (
                      <div>
                        <h4 className="text-xs font-semibold text-gray-600 mb-2">
                          Eligibility Criteria (Raw Text)
                        </h4>
                        <p className="text-xs text-gray-600 whitespace-pre-line">
                          {trial.eligibility_criteria_text}
                        </p>
                      </div>
                    ) : (
                      <p className="text-xs text-gray-400">
                        No structured eligibility criteria available for this trial.
                      </p>
                    )}

                    {/* Locations */}
                    {trial.locations.length > 0 && (
                      <div className="mt-4 pt-3 border-t border-gray-200">
                        <h4 className="text-xs font-semibold text-gray-600 mb-2">
                          Trial Locations
                        </h4>
                        <div className="flex flex-wrap gap-2">
                          {trial.locations.slice(0, 5).map((loc, i) => (
                            <span
                              key={i}
                              className="flex items-center gap-1 rounded-full bg-white px-2.5 py-1 text-[10px] text-gray-600 ring-1 ring-gray-200"
                            >
                              <MapPin className="h-2.5 w-2.5" />
                              {[loc.facility, loc.city, loc.state]
                                .filter(Boolean)
                                .join(", ")}
                            </span>
                          ))}
                          {trial.locations.length > 5 && (
                            <span className="rounded-full bg-gray-100 px-2.5 py-1 text-[10px] text-gray-500">
                              +{trial.locations.length - 5} more
                            </span>
                          )}
                        </div>
                      </div>
                    )}

                    {/* Contacts */}
                    {trial.contacts.length > 0 && (
                      <div className="mt-3 pt-3 border-t border-gray-200">
                        <h4 className="text-xs font-semibold text-gray-600 mb-2">
                          Contacts
                        </h4>
                        <div className="flex flex-wrap gap-3">
                          {trial.contacts.map((contact, i) => (
                            <div key={i} className="text-xs text-gray-600">
                              <span className="font-medium">{contact.name}</span>
                              {contact.role && <span className="text-gray-400"> ({contact.role})</span>}
                              {contact.email && (
                                <span className="ml-1 text-brand-600">{contact.email}</span>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {/* ---- Loading ---- */}
      {loading && (
        <div className="flex h-32 items-center justify-center">
          <div className="flex items-center gap-3 text-sm text-gray-500">
            <Loader2 className="h-5 w-5 animate-spin text-brand-600" />
            Searching ClinicalTrials.gov...
          </div>
        </div>
      )}
    </div>
  );
}
