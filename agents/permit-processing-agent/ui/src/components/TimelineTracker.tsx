import { useState } from "react";

interface Phase {
  name: string;
  days: number;
  status: "completed" | "current" | "pending";
}

const SAMPLE_PHASES: Phase[] = [
  { name: "Application Intake", days: 2, status: "completed" },
  { name: "Completeness Check", days: 1, status: "completed" },
  { name: "Plan Review - Structural", days: 10, status: "current" },
  { name: "Plan Review - Fire", days: 7, status: "pending" },
  { name: "Plan Review - Zoning", days: 5, status: "pending" },
  { name: "Corrections (if needed)", days: 5, status: "pending" },
  { name: "Approval & Issuance", days: 2, status: "pending" },
];

export default function TimelineTracker() {
  const [phases] = useState<Phase[]>(SAMPLE_PHASES);

  const totalDays = phases.reduce((sum, p) => sum + p.days, 0);
  const completedDays = phases.filter((p) => p.status === "completed").reduce((sum, p) => sum + p.days, 0);
  const progressPct = Math.round((completedDays / totalDays) * 100);

  return (
    <div>
      <h2 className="text-2xl font-bold text-gov-900 mb-6">Application Timeline</h2>

      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="flex justify-between items-center mb-3">
          <span className="text-sm text-gray-600">Overall Progress</span>
          <span className="text-sm font-medium text-gov-700">{progressPct}% ({completedDays} of {totalDays} business days)</span>
        </div>
        <div className="w-full h-3 bg-gray-200 rounded-full">
          <div className="h-3 bg-gov-600 rounded-full transition-all" style={{ width: `${progressPct}%` }} />
        </div>
      </div>

      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gov-800 mb-4">Review Phases</h3>
        <div className="relative">
          {/* Vertical line */}
          <div className="absolute left-4 top-0 bottom-0 w-0.5 bg-gray-200" />

          <div className="space-y-6">
            {phases.map((phase, i) => (
              <div key={i} className="flex gap-4 items-start relative">
                <div className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold z-10 ${
                  phase.status === "completed" ? "bg-green-500 text-white" :
                  phase.status === "current" ? "bg-blue-500 text-white animate-pulse" :
                  "bg-gray-200 text-gray-500"
                }`}>
                  {phase.status === "completed" ? "\u2713" : i + 1}
                </div>
                <div className="flex-1 pb-2">
                  <div className="flex justify-between items-start">
                    <p className={`font-medium ${phase.status === "pending" ? "text-gray-400" : "text-gray-800"}`}>{phase.name}</p>
                    <span className="text-xs text-gray-500">{phase.days} business days</span>
                  </div>
                  <p className={`text-xs mt-0.5 ${
                    phase.status === "completed" ? "text-green-600" :
                    phase.status === "current" ? "text-blue-600" :
                    "text-gray-400"
                  }`}>
                    {phase.status === "completed" ? "Completed" :
                     phase.status === "current" ? "In Progress" :
                     "Pending"}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
