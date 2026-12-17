import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { fetchApplication, runEligibilityCheck } from "../api";
import type { Application } from "../types";
import clsx from "clsx";

const STATUS_COLORS: Record<string, string> = {
  submitted: "bg-gray-100 text-gray-700",
  eligibility_check: "bg-yellow-100 text-yellow-700",
  in_review: "bg-blue-100 text-blue-700",
  panel_review: "bg-indigo-100 text-indigo-700",
  recommended: "bg-green-100 text-green-700",
  not_recommended: "bg-red-100 text-red-700",
  awarded: "bg-purple-100 text-purple-700",
  declined: "bg-red-200 text-red-800",
  withdrawn: "bg-gray-200 text-gray-500",
};

export default function ApplicationReview() {
  const { id } = useParams<{ id: string }>();
  const [app, setApp] = useState<Application | null>(null);
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    fetchApplication(id)
      .then((res) => setApp(res.data))
      .finally(() => setLoading(false));
  }, [id]);

  const handleEligibilityCheck = async () => {
    if (!id) return;
    setChecking(true);
    try {
      await runEligibilityCheck(id);
      const res = await fetchApplication(id);
      setApp(res.data);
    } finally {
      setChecking(false);
    }
  };

  const fmt = (n: number) =>
    new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(n);

  if (loading) return <div className="text-center py-12 text-gray-500">Loading application...</div>;
  if (!app) return <div className="text-center py-12 text-gray-500">Application not found.</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">{app.project_title}</h1>
          <p className="text-gray-500">{app.application_number} &middot; {app.applicant_name}</p>
        </div>
        <span className={clsx("px-3 py-1 rounded-full text-sm font-medium", STATUS_COLORS[app.status])}>
          {app.status.replace("_", " ")}
        </span>
      </div>

      <div className="grid md:grid-cols-3 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow-sm border p-4">
          <h3 className="text-sm text-gray-500 mb-1">Requested Amount</h3>
          <p className="text-xl font-bold">{fmt(app.requested_amount)}</p>
        </div>
        <div className="bg-white rounded-lg shadow-sm border p-4">
          <h3 className="text-sm text-gray-500 mb-1">Composite Score</h3>
          <p className="text-xl font-bold">{app.composite_score ?? "Pending"}</p>
        </div>
        <div className="bg-white rounded-lg shadow-sm border p-4">
          <h3 className="text-sm text-gray-500 mb-1">Risk Level</h3>
          <p className={clsx("text-xl font-bold", {
            "text-green-600": app.risk_level === "low",
            "text-yellow-600": app.risk_level === "moderate",
            "text-red-600": app.risk_level === "high",
          })}>
            {app.risk_level ?? "Not assessed"}
          </p>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow-sm border p-5 mb-6">
        <h2 className="font-semibold text-lg mb-3">Project Abstract</h2>
        <p className="text-gray-700 whitespace-pre-wrap">{app.project_abstract}</p>
      </div>

      {app.key_personnel && app.key_personnel.length > 0 && (
        <div className="bg-white rounded-lg shadow-sm border p-5 mb-6">
          <h2 className="font-semibold text-lg mb-3">Key Personnel</h2>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b">
                <th className="text-left py-2">Name</th>
                <th className="text-left py-2">Role</th>
                <th className="text-left py-2">Organization</th>
              </tr>
            </thead>
            <tbody>
              {app.key_personnel.map((p, i) => (
                <tr key={i} className="border-b last:border-0">
                  <td className="py-2">{p.name}</td>
                  <td className="py-2">{p.role}</td>
                  <td className="py-2">{p.organization ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="flex flex-wrap gap-3 mb-6">
        <button
          onClick={handleEligibilityCheck}
          disabled={checking}
          className="px-4 py-2 bg-brand-600 text-white rounded-md text-sm font-medium hover:bg-brand-700 disabled:opacity-50"
        >
          {checking ? "Checking..." : "Run Eligibility Check"}
        </button>
        <Link
          to={`/applications/${id}/eligibility`}
          className="px-4 py-2 border rounded-md text-sm font-medium hover:bg-gray-50"
        >
          Eligibility Results
        </Link>
        <Link
          to={`/applications/${id}/budget`}
          className="px-4 py-2 border rounded-md text-sm font-medium hover:bg-gray-50"
        >
          Budget Review
        </Link>
        <Link
          to={`/applications/${id}/scoring`}
          className="px-4 py-2 border rounded-md text-sm font-medium hover:bg-gray-50"
        >
          Scoring Matrix
        </Link>
      </div>
    </div>
  );
}
