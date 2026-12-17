import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { fetchApplication } from "../api";
import type { Application, EligibilityCheck } from "../types";
import clsx from "clsx";

const RESULT_STYLES: Record<string, { bg: string; text: string; label: string }> = {
  pass: { bg: "bg-green-100", text: "text-green-700", label: "PASS" },
  fail: { bg: "bg-red-100", text: "text-red-700", label: "FAIL" },
  warning: { bg: "bg-yellow-100", text: "text-yellow-700", label: "WARNING" },
  "n/a": { bg: "bg-gray-100", text: "text-gray-500", label: "N/A" },
};

export default function EligibilityPanel() {
  const { id } = useParams<{ id: string }>();
  const [app, setApp] = useState<Application | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    fetchApplication(id)
      .then((res) => setApp(res.data))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="text-center py-12 text-gray-500">Loading...</div>;
  if (!app) return <div className="text-center py-12 text-gray-500">Application not found.</div>;

  const checks = app.eligibility_checks ?? [];
  const passCount = checks.filter((c) => c.result === "pass").length;
  const failCount = checks.filter((c) => c.result === "fail").length;
  const warnCount = checks.filter((c) => c.result === "warning").length;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-2">Eligibility Screening</h1>
      <p className="text-gray-500 mb-6">{app.applicant_name} &middot; {app.application_number}</p>

      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-green-50 border border-green-200 rounded-lg p-4 text-center">
          <p className="text-3xl font-bold text-green-700">{passCount}</p>
          <p className="text-sm text-green-600">Passed</p>
        </div>
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-center">
          <p className="text-3xl font-bold text-red-700">{failCount}</p>
          <p className="text-sm text-red-600">Failed</p>
        </div>
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 text-center">
          <p className="text-3xl font-bold text-yellow-700">{warnCount}</p>
          <p className="text-sm text-yellow-600">Warnings</p>
        </div>
      </div>

      {checks.length === 0 ? (
        <p className="text-gray-500 text-center py-8">No eligibility checks have been run yet.</p>
      ) : (
        <div className="space-y-3">
          {checks.map((check) => {
            const style = RESULT_STYLES[check.result] ?? RESULT_STYLES["n/a"];
            return (
              <div key={check.id} className="bg-white border rounded-lg p-4 flex items-start gap-4">
                <span className={clsx("px-2 py-0.5 rounded text-xs font-bold", style.bg, style.text)}>
                  {style.label}
                </span>
                <div className="flex-1">
                  <h3 className="font-medium">{check.check_name}</h3>
                  <p className="text-sm text-gray-500 mt-0.5">{check.check_category}</p>
                  <p className="text-sm text-gray-700 mt-1">{check.details}</p>
                </div>
                <span className="text-xs text-gray-400">
                  {new Date(check.checked_at).toLocaleString()}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
