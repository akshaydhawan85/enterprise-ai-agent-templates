import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { fetchApplication } from "../api";
import type { Application, BudgetItem } from "../types";
import clsx from "clsx";

const CATEGORY_LABELS: Record<string, string> = {
  personnel: "Personnel",
  fringe_benefits: "Fringe Benefits",
  travel: "Travel",
  equipment: "Equipment",
  supplies: "Supplies",
  contractual: "Contractual",
  construction: "Construction",
  other_direct: "Other Direct",
  indirect: "Indirect (F&A)",
};

export default function BudgetReview() {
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

  const fmt = (n: number) =>
    new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(n);

  if (loading) return <div className="text-center py-12 text-gray-500">Loading...</div>;
  if (!app) return <div className="text-center py-12 text-gray-500">Application not found.</div>;

  const items = app.budget_items ?? [];
  const totalFederal = items.reduce((s, i) => s + i.federal_amount, 0);
  const totalNonFederal = items.reduce((s, i) => s + i.non_federal_amount, 0);
  const totalBudget = items.reduce((s, i) => s + i.total_amount, 0);

  // Group by category
  const byCategory = items.reduce<Record<string, BudgetItem[]>>((acc, item) => {
    const cat = item.category;
    if (!acc[cat]) acc[cat] = [];
    acc[cat].push(item);
    return acc;
  }, {});

  return (
    <div>
      <h1 className="text-2xl font-bold mb-2">Budget Review</h1>
      <p className="text-gray-500 mb-6">{app.applicant_name} &middot; {app.application_number}</p>

      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Federal Share</p>
          <p className="text-xl font-bold">{fmt(totalFederal)}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Non-Federal Share</p>
          <p className="text-xl font-bold">{fmt(totalNonFederal)}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Total Budget</p>
          <p className="text-xl font-bold">{fmt(totalBudget)}</p>
        </div>
      </div>

      {items.length === 0 ? (
        <p className="text-gray-500 text-center py-8">No budget items.</p>
      ) : (
        <div className="space-y-6">
          {Object.entries(byCategory).map(([category, catItems]) => {
            const catTotal = catItems.reduce((s, i) => s + i.total_amount, 0);
            const pct = totalBudget > 0 ? ((catTotal / totalBudget) * 100).toFixed(1) : "0";
            return (
              <div key={category} className="bg-white border rounded-lg overflow-hidden">
                <div className="bg-gray-50 px-4 py-3 flex items-center justify-between border-b">
                  <h3 className="font-semibold">
                    {CATEGORY_LABELS[category] ?? category} ({pct}%)
                  </h3>
                  <span className="font-medium">{fmt(catTotal)}</span>
                </div>
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-gray-500">
                      <th className="px-4 py-2">Description</th>
                      <th className="px-4 py-2 text-right">Federal</th>
                      <th className="px-4 py-2 text-right">Non-Federal</th>
                      <th className="px-4 py-2 text-right">Total</th>
                      <th className="px-4 py-2 text-center">Allowable</th>
                      <th className="px-4 py-2 text-center">Prior Approval</th>
                    </tr>
                  </thead>
                  <tbody>
                    {catItems.map((item) => (
                      <tr key={item.id} className="border-b last:border-0">
                        <td className="px-4 py-2">
                          {item.description}
                          {item.allowability_notes && (
                            <p className="text-xs text-gray-500 mt-0.5">{item.allowability_notes}</p>
                          )}
                        </td>
                        <td className="px-4 py-2 text-right">{fmt(item.federal_amount)}</td>
                        <td className="px-4 py-2 text-right">{fmt(item.non_federal_amount)}</td>
                        <td className="px-4 py-2 text-right font-medium">{fmt(item.total_amount)}</td>
                        <td className="px-4 py-2 text-center">
                          {item.is_allowable == null ? (
                            <span className="text-gray-400">--</span>
                          ) : item.is_allowable ? (
                            <span className="text-green-600 font-medium">Yes</span>
                          ) : (
                            <span className="text-red-600 font-medium">No</span>
                          )}
                        </td>
                        <td className="px-4 py-2 text-center">
                          {item.requires_prior_approval ? (
                            <span className="text-yellow-600 font-medium">Required</span>
                          ) : (
                            <span className="text-gray-400">--</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
