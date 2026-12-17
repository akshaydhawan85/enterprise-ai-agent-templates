import { useInspections } from "../hooks/useInspections";

const resultStyles: Record<string, string> = {
  pass: "bg-green-100 text-green-700",
  fail: "bg-red-100 text-red-700",
  partial: "bg-yellow-100 text-yellow-700",
  cancelled: "bg-gray-100 text-gray-700",
  not_ready: "bg-orange-100 text-orange-700",
};

const typeLabels: Record<string, string> = {
  foundation: "Foundation",
  framing: "Framing",
  insulation: "Insulation",
  drywall: "Drywall",
  electrical_underground: "Electrical Underground",
  electrical_rough: "Electrical Rough-in",
  electrical_service: "Electrical Service",
  plumbing_underground: "Plumbing Underground",
  plumbing_rough: "Plumbing Rough-in",
  plumbing_water_test: "Plumbing Water Test",
  mechanical_rough: "Mechanical Rough-in",
  final: "Final",
  electrical_final: "Electrical Final",
  plumbing_final: "Plumbing Final",
  mechanical_final: "Mechanical Final",
};

export default function InspectionCalendar() {
  const { inspections, loading } = useInspections();

  const upcoming = inspections.filter((i) => !i.result);
  const completed = inspections.filter((i) => i.result);

  return (
    <div>
      <h2 className="text-2xl font-bold text-gov-900 mb-6">Inspection Schedule</h2>

      <div className="grid grid-cols-2 gap-6">
        <div>
          <h3 className="text-lg font-semibold text-gov-800 mb-3">Upcoming Inspections</h3>
          {loading ? (
            <p className="text-gray-400">Loading...</p>
          ) : upcoming.length === 0 ? (
            <p className="text-gray-400 bg-white rounded-lg shadow p-4">No upcoming inspections</p>
          ) : (
            <div className="space-y-3">
              {upcoming.map((insp) => (
                <div key={insp.id} className="bg-white rounded-lg shadow p-4">
                  <div className="flex justify-between items-start">
                    <div>
                      <p className="font-medium text-gray-800">{typeLabels[insp.inspection_type] || insp.inspection_type}</p>
                      <p className="text-sm text-gray-500 mt-1">
                        {insp.scheduled_date || "Not scheduled"} {insp.scheduled_time_slot ? `(${insp.scheduled_time_slot})` : ""}
                      </p>
                    </div>
                    {insp.is_reinspection && (
                      <span className="text-xs bg-orange-100 text-orange-700 px-2 py-0.5 rounded-full">Re-inspection #{insp.attempt_number}</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div>
          <h3 className="text-lg font-semibold text-gov-800 mb-3">Completed Inspections</h3>
          {completed.length === 0 ? (
            <p className="text-gray-400 bg-white rounded-lg shadow p-4">No completed inspections</p>
          ) : (
            <div className="space-y-3">
              {completed.map((insp) => (
                <div key={insp.id} className="bg-white rounded-lg shadow p-4">
                  <div className="flex justify-between items-start">
                    <div>
                      <p className="font-medium text-gray-800">{typeLabels[insp.inspection_type] || insp.inspection_type}</p>
                      <p className="text-sm text-gray-500 mt-1">{insp.completed_at ? new Date(insp.completed_at).toLocaleDateString() : ""}</p>
                    </div>
                    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${resultStyles[insp.result || ""] || ""}`}>
                      {insp.result?.toUpperCase()}
                    </span>
                  </div>
                  {insp.correction_items && insp.correction_items.length > 0 && (
                    <div className="mt-2 text-xs text-gray-600">
                      <p className="font-medium">Corrections needed:</p>
                      <ul className="list-disc list-inside mt-1">
                        {insp.correction_items.map((item, i) => <li key={i}>{String(item)}</li>)}
                      </ul>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
