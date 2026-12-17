import React, { useEffect, useState } from "react";
import { getObligations } from "../api";
import type { Obligation } from "../types";

interface Props {
  contractId: string;
}

interface ObligationCalendar {
  upcoming: Obligation[];
  overdue: Obligation[];
  completed: Obligation[];
  renewal_dates: Obligation[];
  notice_deadlines: Obligation[];
}

const TYPE_COLORS: Record<string, string> = {
  payment: "bg-green-100 text-green-800",
  delivery: "bg-blue-100 text-blue-800",
  performance: "bg-purple-100 text-purple-800",
  notice: "bg-amber-100 text-amber-800",
  renewal: "bg-cyan-100 text-cyan-800",
  termination: "bg-red-100 text-red-800",
  reporting: "bg-indigo-100 text-indigo-800",
  compliance: "bg-slate-100 text-slate-800",
};

export function ObligationTracker({ contractId }: Props) {
  const [calendar, setCalendar] = useState<ObligationCalendar | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getObligations(contractId)
      .then((data) => setCalendar(data as ObligationCalendar))
      .finally(() => setLoading(false));
  }, [contractId]);

  if (loading) return <p className="text-gray-500">Loading obligations...</p>;
  if (!calendar) return <p className="text-red-500">Obligation data unavailable</p>;

  const renderSection = (title: string, items: Obligation[], color: string) => (
    <div className="bg-white rounded-lg border p-4">
      <h3 className={`text-sm font-semibold mb-3 flex items-center gap-2`}>
        <span className={`w-2 h-2 rounded-full ${color}`} />
        {title} ({items.length})
      </h3>
      {items.length === 0 ? (
        <p className="text-xs text-gray-400">None</p>
      ) : (
        <div className="space-y-2">
          {items.map((obl) => (
            <div key={obl.id} className="flex items-start gap-2 text-sm p-2 bg-gray-50 rounded">
              <span className={`px-2 py-0.5 rounded text-xs font-medium flex-shrink-0 ${TYPE_COLORS[obl.obligation_type] || TYPE_COLORS.compliance}`}>
                {obl.obligation_type}
              </span>
              <div className="flex-1">
                <p className="font-medium">{obl.description}</p>
                <div className="flex items-center gap-3 mt-1 text-xs text-gray-500">
                  <span>Party: {obl.responsible_party}</span>
                  {obl.deadline_description && <span>{obl.deadline_description}</span>}
                  {obl.amount && <span>${obl.amount.toLocaleString()}</span>}
                  {obl.advance_notice_days && <span>{obl.advance_notice_days}d notice</span>}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Obligations & Deadlines</h2>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {renderSection("Overdue", calendar.overdue, "bg-red-500")}
        {renderSection("Upcoming", calendar.upcoming, "bg-blue-500")}
        {renderSection("Renewal Dates", calendar.renewal_dates, "bg-cyan-500")}
        {renderSection("Notice Deadlines", calendar.notice_deadlines, "bg-amber-500")}
        {renderSection("Completed", calendar.completed, "bg-green-500")}
      </div>
    </div>
  );
}
