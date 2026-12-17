import { useEffect, useState } from "react";
import { fetchComplianceChecks } from "../api";
import type { ComplianceCheck } from "../types";
import clsx from "clsx";

const STATUS_STYLES: Record<string, { bg: string; text: string }> = {
  compliant: { bg: "bg-green-100", text: "text-green-700" },
  non_compliant: { bg: "bg-red-100", text: "text-red-700" },
  needs_review: { bg: "bg-yellow-100", text: "text-yellow-700" },
  "n/a": { bg: "bg-gray-100", text: "text-gray-500" },
};

export default function ComplianceTracker() {
  const [applicationId, setApplicationId] = useState("");
  const [checks, setChecks] = useState<ComplianceCheck[]>([]);
  const [loading, setLoading] = useState(false);

  const loadChecks = () => {
    if (!applicationId.trim()) return;
    setLoading(true);
    fetchComplianceChecks(applicationId)
      .then((res) => setChecks(res.data))
      .finally(() => setLoading(false));
  };

  const areas = [...new Set(checks.map((c) => c.area))];

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Compliance Monitoring</h1>

      <div className="flex gap-3 mb-6">
        <input
          type="text"
          placeholder="Enter Application ID"
          className="flex-1 border rounded-md px-3 py-2 text-sm"
          value={applicationId}
          onChange={(e) => setApplicationId(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && loadChecks()}
        />
        <button
          onClick={loadChecks}
          disabled={loading}
          className="px-4 py-2 bg-brand-600 text-white rounded-md text-sm font-medium hover:bg-brand-700 disabled:opacity-50"
        >
          {loading ? "Loading..." : "Load Checks"}
        </button>
      </div>

      {checks.length > 0 && (
        <div className="grid grid-cols-4 gap-4 mb-6">
          <div className="bg-green-50 border border-green-200 rounded-lg p-3 text-center">
            <p className="text-2xl font-bold text-green-700">
              {checks.filter((c) => c.status === "compliant").length}
            </p>
            <p className="text-xs text-green-600">Compliant</p>
          </div>
          <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-center">
            <p className="text-2xl font-bold text-red-700">
              {checks.filter((c) => c.status === "non_compliant").length}
            </p>
            <p className="text-xs text-red-600">Non-Compliant</p>
          </div>
          <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-3 text-center">
            <p className="text-2xl font-bold text-yellow-700">
              {checks.filter((c) => c.status === "needs_review").length}
            </p>
            <p className="text-xs text-yellow-600">Needs Review</p>
          </div>
          <div className="bg-gray-50 border rounded-lg p-3 text-center">
            <p className="text-2xl font-bold text-gray-500">
              {checks.filter((c) => c.status === "n/a").length}
            </p>
            <p className="text-xs text-gray-500">N/A</p>
          </div>
        </div>
      )}

      {areas.map((area) => {
        const areaChecks = checks.filter((c) => c.area === area);
        return (
          <div key={area} className="bg-white border rounded-lg mb-4 overflow-hidden">
            <div className="bg-gray-50 px-4 py-3 border-b">
              <h3 className="font-semibold capitalize">{area.replace("_", " ")}</h3>
            </div>
            <div className="divide-y">
              {areaChecks.map((check) => {
                const style = STATUS_STYLES[check.status] ?? STATUS_STYLES["n/a"];
                return (
                  <div key={check.id} className="px-4 py-3 flex items-start gap-3">
                    <span className={clsx("px-2 py-0.5 rounded text-xs font-bold mt-0.5", style.bg, style.text)}>
                      {check.status.replace("_", " ").toUpperCase()}
                    </span>
                    <div className="flex-1">
                      <p className="font-medium">{check.requirement}</p>
                      {check.cfr_reference && (
                        <p className="text-xs text-gray-400">{check.cfr_reference}</p>
                      )}
                      <p className="text-sm text-gray-600 mt-0.5">{check.details}</p>
                      {check.corrective_action && (
                        <p className="text-sm text-red-600 mt-1">
                          Corrective action: {check.corrective_action}
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
