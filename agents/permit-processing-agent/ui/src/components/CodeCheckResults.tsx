import { useState } from "react";

interface CodeCheckItem {
  code: string;
  section: string;
  description: string;
  status: "pass" | "fail" | "info";
}

const SAMPLE_CHECKS: CodeCheckItem[] = [
  { code: "IBC 2021", section: "Table 506.2", description: "Allowable area and height for occupancy/construction type", status: "pass" },
  { code: "IBC 2021", section: "Chapter 10", description: "Means of egress: exit width, travel distance, number of exits", status: "pass" },
  { code: "IBC 2021", section: "Table 508.4", description: "Required separation of occupancies (fire-resistance rating)", status: "info" },
  { code: "ICC A117.1", section: "Chapter 4", description: "Accessible routes, parking, doorways (32\" clear min)", status: "pass" },
  { code: "IECC 2021", section: "Table R402.1", description: "Insulation R-values by climate zone", status: "fail" },
  { code: "IBC 2021", section: "Section 903", description: "Automatic sprinkler system requirements", status: "pass" },
  { code: "IFC 2021", section: "Section 907", description: "Fire alarm and detection systems", status: "info" },
  { code: "IPC 2021", section: "Chapter 4", description: "Fixture requirements and drainage", status: "pass" },
];

export default function CodeCheckResults() {
  const [checks] = useState<CodeCheckItem[]>(SAMPLE_CHECKS);

  const passCount = checks.filter((c) => c.status === "pass").length;
  const failCount = checks.filter((c) => c.status === "fail").length;
  const infoCount = checks.filter((c) => c.status === "info").length;

  return (
    <div>
      <h2 className="text-2xl font-bold text-gov-900 mb-6">Code Compliance Results</h2>

      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-4 border-l-4 border-green-500">
          <p className="text-sm text-gray-500">Passing</p>
          <p className="text-3xl font-bold text-green-600">{passCount}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4 border-l-4 border-red-500">
          <p className="text-sm text-gray-500">Failing</p>
          <p className="text-3xl font-bold text-red-600">{failCount}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4 border-l-4 border-blue-500">
          <p className="text-sm text-gray-500">Informational</p>
          <p className="text-3xl font-bold text-blue-600">{infoCount}</p>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow">
        <div className="px-4 py-3 border-b bg-gov-50">
          <h3 className="font-semibold text-gov-700">Detailed Check Results</h3>
        </div>
        <div className="divide-y">
          {checks.map((check, i) => (
            <div key={i} className="px-4 py-3 flex items-start gap-4">
              <div className="mt-0.5">
                {check.status === "pass" && <span className="inline-block w-3 h-3 rounded-full bg-green-500" />}
                {check.status === "fail" && <span className="inline-block w-3 h-3 rounded-full bg-red-500" />}
                {check.status === "info" && <span className="inline-block w-3 h-3 rounded-full bg-blue-500" />}
              </div>
              <div className="flex-1">
                <p className="text-sm font-medium text-gray-800">{check.description}</p>
                <p className="text-xs text-gray-500 mt-0.5">{check.code} {check.section}</p>
              </div>
              <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${
                check.status === "pass" ? "bg-green-100 text-green-700" :
                check.status === "fail" ? "bg-red-100 text-red-700" :
                "bg-blue-100 text-blue-700"
              }`}>
                {check.status.toUpperCase()}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
