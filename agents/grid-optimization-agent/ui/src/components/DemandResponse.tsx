import React from "react";
import clsx from "clsx";

interface DRProgramSummary {
  name: string;
  type: string;
  capacity: number;
  enrolled: number;
  eventsUsed: number;
  maxEvents: number;
  active: boolean;
}

const PROGRAMS: DRProgramSummary[] = [
  { name: "Residential AC Control", type: "DLC", capacity: 200, enrolled: 15000, eventsUsed: 5, maxEvents: 20, active: true },
  { name: "Commercial Interruptible", type: "Interruptible", capacity: 350, enrolled: 120, eventsUsed: 3, maxEvents: 15, active: true },
  { name: "Industrial Curtailment", type: "Interruptible", capacity: 500, enrolled: 25, eventsUsed: 2, maxEvents: 10, active: true },
  { name: "Economic DR - Large C&I", type: "Economic", capacity: 400, enrolled: 80, eventsUsed: 8, maxEvents: 20, active: true },
  { name: "Emergency Load Shed", type: "Emergency", capacity: 800, enrolled: 50, eventsUsed: 0, maxEvents: 5, active: true },
];

const RECENT_EVENTS = [
  { id: "DRE-001", program: "Economic DR", start: "2024-08-15 14:00", end: "2024-08-15 18:00", requested: 300, delivered: 275, status: "settled", payment: 16500 },
  { id: "DRE-002", program: "Residential AC", start: "2024-08-15 15:00", end: "2024-08-15 19:00", requested: 150, delivered: 142, status: "settled", payment: 8520 },
  { id: "DRE-003", program: "Commercial", start: "2024-08-20 13:00", end: "2024-08-20 17:00", requested: 200, delivered: null, status: "pending", payment: null },
];

const STATUS_STYLE: Record<string, string> = {
  settled: "bg-green-900 text-green-300",
  completed: "bg-blue-900 text-blue-300",
  active: "bg-yellow-900 text-yellow-300",
  pending: "bg-gray-800 text-gray-400",
  cancelled: "bg-red-900 text-red-300",
};

export default function DemandResponse() {
  const totalCapacity = PROGRAMS.reduce((s, p) => s + p.capacity, 0);
  const totalEnrolled = PROGRAMS.reduce((s, p) => s + p.enrolled, 0);

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Demand Response</h2>

      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Total DR Capacity</p>
          <p className="text-2xl font-bold">{totalCapacity.toLocaleString()} MW</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Enrolled Customers</p>
          <p className="text-2xl font-bold">{totalEnrolled.toLocaleString()}</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Active Programs</p>
          <p className="text-2xl font-bold">{PROGRAMS.filter((p) => p.active).length}</p>
        </div>
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-lg overflow-hidden mb-6">
        <h3 className="text-lg font-semibold p-4 border-b border-gray-800">Programs</h3>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 text-left text-gray-500">
              <th className="px-4 py-3">Program</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3 text-right">Capacity</th>
              <th className="px-4 py-3 text-right">Enrolled</th>
              <th className="px-4 py-3">Events Used</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {PROGRAMS.map((p) => (
              <tr key={p.name} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                <td className="px-4 py-3 font-medium">{p.name}</td>
                <td className="px-4 py-3 text-gray-400">{p.type}</td>
                <td className="px-4 py-3 text-right">{p.capacity} MW</td>
                <td className="px-4 py-3 text-right">{p.enrolled.toLocaleString()}</td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-2">
                    <div className="flex-1 bg-gray-800 rounded-full h-2 max-w-[80px]">
                      <div className="bg-green-500 rounded-full h-2" style={{ width: `${(p.eventsUsed / p.maxEvents) * 100}%` }} />
                    </div>
                    <span className="text-xs text-gray-500">{p.eventsUsed}/{p.maxEvents}</span>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <span className={clsx("text-xs px-2 py-1 rounded", p.active ? "bg-green-900 text-green-300" : "bg-gray-800 text-gray-500")}>
                    {p.active ? "Active" : "Inactive"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-lg overflow-hidden">
        <h3 className="text-lg font-semibold p-4 border-b border-gray-800">Recent Events</h3>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 text-left text-gray-500">
              <th className="px-4 py-3">Event ID</th>
              <th className="px-4 py-3">Program</th>
              <th className="px-4 py-3">Window</th>
              <th className="px-4 py-3 text-right">Requested</th>
              <th className="px-4 py-3 text-right">Delivered</th>
              <th className="px-4 py-3 text-right">Payment</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {RECENT_EVENTS.map((e) => (
              <tr key={e.id} className="border-b border-gray-800/50">
                <td className="px-4 py-3 font-mono text-xs">{e.id}</td>
                <td className="px-4 py-3">{e.program}</td>
                <td className="px-4 py-3 text-xs text-gray-400">{e.start} - {e.end.split(" ")[1]}</td>
                <td className="px-4 py-3 text-right">{e.requested} MW</td>
                <td className="px-4 py-3 text-right">{e.delivered ?? "-"} MW</td>
                <td className="px-4 py-3 text-right">{e.payment ? `$${e.payment.toLocaleString()}` : "-"}</td>
                <td className="px-4 py-3">
                  <span className={clsx("text-xs px-2 py-1 rounded", STATUS_STYLE[e.status])}>{e.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
