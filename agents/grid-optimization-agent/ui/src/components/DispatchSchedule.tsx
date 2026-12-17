import React from "react";
import clsx from "clsx";

interface DispatchUnit {
  name: string;
  fuelType: string;
  capacity: number;
  output: number;
  cost: number;
  status: string;
}

const DISPATCH_UNITS: DispatchUnit[] = [
  { name: "Solar Farm 1", fuelType: "solar", capacity: 400, output: 380, cost: 0, status: "committed" },
  { name: "Wind Farm 1", fuelType: "wind", capacity: 300, output: 220, cost: 0, status: "committed" },
  { name: "Hydro Plant 1", fuelType: "hydro", capacity: 500, output: 400, cost: 5, status: "committed" },
  { name: "Nuclear Station 1", fuelType: "nuclear", capacity: 1000, output: 950, cost: 10, status: "must_run" },
  { name: "Nuclear Station 2", fuelType: "nuclear", capacity: 1000, output: 950, cost: 10, status: "must_run" },
  { name: "Gas CC Unit 1", fuelType: "gas_cc", capacity: 500, output: 450, cost: 30, status: "committed" },
  { name: "Gas CC Unit 2", fuelType: "gas_cc", capacity: 500, output: 380, cost: 32, status: "committed" },
  { name: "Coal Plant 1", fuelType: "coal", capacity: 600, output: 500, cost: 38, status: "committed" },
  { name: "Gas CT Unit 1", fuelType: "gas_ct", capacity: 200, output: 0, cost: 60, status: "decommitted" },
  { name: "Gas CT Unit 2", fuelType: "gas_ct", capacity: 200, output: 0, cost: 65, status: "decommitted" },
];

const STATUS_BADGE: Record<string, string> = {
  committed: "bg-green-900 text-green-300",
  must_run: "bg-purple-900 text-purple-300",
  decommitted: "bg-gray-800 text-gray-500",
  curtailed: "bg-yellow-900 text-yellow-300",
};

export default function DispatchSchedule() {
  const totalGen = DISPATCH_UNITS.reduce((s, u) => s + u.output, 0);
  const totalCost = DISPATCH_UNITS.reduce((s, u) => s + u.output * u.cost, 0);
  const marginalUnit = DISPATCH_UNITS.filter((u) => u.output > 0).sort((a, b) => b.cost - a.cost)[0];

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Dispatch Schedule</h2>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Total Generation</p>
          <p className="text-2xl font-bold">{totalGen.toLocaleString()} MW</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Total Cost</p>
          <p className="text-2xl font-bold">${totalCost.toLocaleString()}/hr</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">System Lambda</p>
          <p className="text-2xl font-bold">${marginalUnit?.cost ?? 0}/MWh</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <p className="text-xs text-gray-500">Marginal Unit</p>
          <p className="text-lg font-bold">{marginalUnit?.name ?? "N/A"}</p>
        </div>
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 text-left text-gray-500">
              <th className="px-4 py-3">Generator</th>
              <th className="px-4 py-3">Fuel</th>
              <th className="px-4 py-3 text-right">Capacity</th>
              <th className="px-4 py-3 text-right">Output</th>
              <th className="px-4 py-3">Utilization</th>
              <th className="px-4 py-3 text-right">$/MWh</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {DISPATCH_UNITS.map((u) => {
              const util = u.capacity > 0 ? (u.output / u.capacity) * 100 : 0;
              return (
                <tr key={u.name} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                  <td className="px-4 py-3 font-medium">{u.name}</td>
                  <td className="px-4 py-3 capitalize text-gray-400">{u.fuelType.replace("_", " ")}</td>
                  <td className="px-4 py-3 text-right">{u.capacity} MW</td>
                  <td className="px-4 py-3 text-right font-mono">{u.output} MW</td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <div className="flex-1 bg-gray-800 rounded-full h-2 max-w-[100px]">
                        <div className="bg-green-500 rounded-full h-2" style={{ width: `${util}%` }} />
                      </div>
                      <span className="text-xs text-gray-500 w-10">{util.toFixed(0)}%</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right font-mono">${u.cost}</td>
                  <td className="px-4 py-3">
                    <span className={clsx("text-xs px-2 py-1 rounded", STATUS_BADGE[u.status] || "bg-gray-800")}>
                      {u.status}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
