import { useState } from "react";
import { Activity, AlertTriangle, Package, Truck } from "lucide-react";

type TabId = "risk" | "inventory" | "logistics";

interface TabDef {
  id: TabId;
  label: string;
  icon: React.ReactNode;
}

const TABS: TabDef[] = [
  { id: "risk", label: "Risk Analyst", icon: <AlertTriangle size={16} /> },
  { id: "inventory", label: "Inventory Planner", icon: <Package size={16} /> },
  { id: "logistics", label: "Logistics Coordinator", icon: <Truck size={16} /> },
];

/* ------------------------------------------------------------------ */
/* Mock specialist outputs (real data arrives from supervisor API)     */
/* ------------------------------------------------------------------ */

const MOCK_RISK = {
  severity: 4,
  justification:
    "Severity 4/5 -- base score for 'weather' is 3, adjusted upward for 4 affected suppliers across critical semiconductor materials in East Asia region. Typhoon path models indicate 72-hour port closure at Shanghai and Ningbo.",
  cascading_impacts: [
    "Tier-1 PCB assembly at Shenzhen may face 5-day material delay",
    "Tier-2 rare-earth supply from Jiangxi at risk of transportation disruption",
    "European distribution centres will exhaust safety stock in 12 days at current demand",
  ],
  duration_estimate: "7-14 days of significant impact; 21 days to full recovery",
  recommendations: [
    "Activate alternative supplier EuroSupply GmbH for critical PCB components",
    "Pre-position air freight for 3 most critical SKUs from Vietnam facility",
    "Increase safety stock targets by 40% for affected materials",
    "Notify tier-1 customers of potential 5-7 day delay window",
  ],
};

const MOCK_INVENTORY = {
  current_position: [
    { material: "MAT-100 (PCB Assembly)", stock: 12400, safety: 8000, dos: 8.2, status: "Above safety stock" },
    { material: "MAT-200 (IC Chip A7)", stock: 5200, safety: 6000, dos: 4.1, status: "Below safety stock" },
    { material: "MAT-300 (Connector Set)", stock: 18900, safety: 10000, dos: 14.5, status: "Adequate" },
    { material: "MAT-400 (Capacitor Kit)", stock: 3100, safety: 4500, dos: 2.8, status: "Critical" },
  ],
  alternative_suppliers: [
    { name: "EuroSupply GmbH", material: "MAT-100", lead_time: 10, reliability: 0.93, cost_delta: "+18%" },
    { name: "Alternate Mfg Co", material: "MAT-200", lead_time: 14, reliability: 0.88, cost_delta: "+8%" },
    { name: "SecondSource Ltd", material: "MAT-400", lead_time: 21, reliability: 0.82, cost_delta: "-5%" },
  ],
  procurement_actions: [
    "Emergency PO for 10,000 units MAT-200 from Alternate Mfg Co (Vietnam)",
    "Expedite open PO-2024-1847 for MAT-400 -- request air freight upgrade",
    "Increase reorder point for MAT-100 from 8,000 to 11,200 units",
  ],
};

const MOCK_LOGISTICS = {
  affected_shipments: [
    {
      tracking: "DHL-78234918",
      carrier: "DHL",
      status: "in_transit",
      origin: "Shanghai",
      destination: "Rotterdam",
      eta: "2024-12-18",
      delay_risk: "HIGH -- port closure expected",
    },
    {
      tracking: "MSK-MSKU9312850",
      carrier: "Maersk",
      status: "at_port",
      origin: "Ningbo",
      destination: "Los Angeles",
      eta: "2024-12-22",
      delay_risk: "MEDIUM -- vessel may be diverted to Busan",
    },
  ],
  rerouting_options: [
    {
      route: "Shanghai -> Busan -> Rotterdam (via transshipment)",
      transit_days: 18,
      cost_delta: "+$2,400",
      mode: "sea",
    },
    {
      route: "Shenzhen -> Frankfurt (air freight)",
      transit_days: 3,
      cost_delta: "+$12,800",
      mode: "air",
    },
    {
      route: "Ho Chi Minh City -> Rotterdam (alternative origin)",
      transit_days: 22,
      cost_delta: "+$800",
      mode: "sea",
    },
  ],
  cost_comparison: [
    { option: "Wait for port reopening", cost: "$0 premium", risk: "7-14 day delay" },
    { option: "Sea transshipment via Busan", cost: "$2,400", risk: "4 day delay" },
    { option: "Air freight critical items", cost: "$12,800", risk: "No delay" },
  ],
};

/* ------------------------------------------------------------------ */
/* Tab content                                                        */
/* ------------------------------------------------------------------ */

function RiskTab() {
  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-red-200 bg-red-50 p-4">
        <p className="text-sm font-semibold text-red-800">
          Severity: {MOCK_RISK.severity}/5 (High)
        </p>
        <p className="mt-1 text-sm text-red-700">{MOCK_RISK.justification}</p>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-gray-800">Cascading Impacts</h3>
        <ul className="mt-2 space-y-1">
          {MOCK_RISK.cascading_impacts.map((impact, i) => (
            <li key={i} className="flex gap-2 text-sm text-gray-600">
              <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-orange-400" />
              {impact}
            </li>
          ))}
        </ul>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-gray-800">Duration Estimate</h3>
        <p className="mt-1 text-sm text-gray-600">{MOCK_RISK.duration_estimate}</p>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-gray-800">Recommendations</h3>
        <ol className="mt-2 space-y-1.5">
          {MOCK_RISK.recommendations.map((rec, i) => (
            <li key={i} className="flex gap-2 text-sm text-gray-600">
              <span className="shrink-0 font-medium text-blue-600">{i + 1}.</span>
              {rec}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

function InventoryTab() {
  return (
    <div className="space-y-5">
      <div>
        <h3 className="text-sm font-semibold text-gray-800">Current Inventory Position</h3>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-medium uppercase text-gray-500">
                <th className="pb-2">Material</th>
                <th className="pb-2 text-right">Stock</th>
                <th className="pb-2 text-right">Safety Stock</th>
                <th className="pb-2 text-right">Days of Supply</th>
                <th className="pb-2 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {MOCK_INVENTORY.current_position.map((row) => (
                <tr key={row.material}>
                  <td className="py-2 font-medium">{row.material}</td>
                  <td className="py-2 text-right">{row.stock.toLocaleString()}</td>
                  <td className="py-2 text-right text-gray-500">{row.safety.toLocaleString()}</td>
                  <td className="py-2 text-right">{row.dos}</td>
                  <td className="py-2 text-right">
                    <span
                      className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                        row.status === "Critical"
                          ? "bg-red-100 text-red-700"
                          : row.status.includes("Below")
                            ? "bg-yellow-100 text-yellow-700"
                            : "bg-green-100 text-green-700"
                      }`}
                    >
                      {row.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-gray-800">Alternative Suppliers</h3>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-medium uppercase text-gray-500">
                <th className="pb-2">Supplier</th>
                <th className="pb-2">Material</th>
                <th className="pb-2 text-right">Lead Time</th>
                <th className="pb-2 text-right">Reliability</th>
                <th className="pb-2 text-right">Cost Delta</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {MOCK_INVENTORY.alternative_suppliers.map((s) => (
                <tr key={s.name + s.material}>
                  <td className="py-2 font-medium">{s.name}</td>
                  <td className="py-2 text-gray-500">{s.material}</td>
                  <td className="py-2 text-right">{s.lead_time}d</td>
                  <td className="py-2 text-right">{(s.reliability * 100).toFixed(0)}%</td>
                  <td className="py-2 text-right text-gray-600">{s.cost_delta}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-gray-800">Procurement Actions</h3>
        <ol className="mt-2 space-y-1.5">
          {MOCK_INVENTORY.procurement_actions.map((a, i) => (
            <li key={i} className="flex gap-2 text-sm text-gray-600">
              <span className="shrink-0 font-medium text-blue-600">{i + 1}.</span>
              {a}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

function LogisticsTab() {
  return (
    <div className="space-y-5">
      <div>
        <h3 className="text-sm font-semibold text-gray-800">Affected Shipments</h3>
        <div className="mt-2 space-y-3">
          {MOCK_LOGISTICS.affected_shipments.map((s) => (
            <div key={s.tracking} className="rounded-lg border border-gray-200 p-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium">{s.tracking}</span>
                <span
                  className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                    s.delay_risk.startsWith("HIGH")
                      ? "bg-red-100 text-red-700"
                      : "bg-yellow-100 text-yellow-700"
                  }`}
                >
                  {s.delay_risk.split(" --")[0]}
                </span>
              </div>
              <p className="mt-1 text-xs text-gray-500">
                {s.carrier} | {s.origin} &rarr; {s.destination} | ETA: {s.eta}
              </p>
              <p className="text-xs text-gray-400">{s.delay_risk.split("-- ")[1]}</p>
            </div>
          ))}
        </div>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-gray-800">Rerouting Options</h3>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-medium uppercase text-gray-500">
                <th className="pb-2">Route</th>
                <th className="pb-2 text-right">Transit</th>
                <th className="pb-2 text-right">Cost Delta</th>
                <th className="pb-2 text-right">Mode</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {MOCK_LOGISTICS.rerouting_options.map((r, i) => (
                <tr key={i}>
                  <td className="py-2">{r.route}</td>
                  <td className="py-2 text-right">{r.transit_days}d</td>
                  <td className="py-2 text-right text-gray-600">{r.cost_delta}</td>
                  <td className="py-2 text-right">
                    <span className="inline-flex rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-700">
                      {r.mode}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-gray-800">Cost Comparison</h3>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-medium uppercase text-gray-500">
                <th className="pb-2">Option</th>
                <th className="pb-2 text-right">Cost</th>
                <th className="pb-2 text-right">Risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {MOCK_LOGISTICS.cost_comparison.map((c, i) => (
                <tr key={i}>
                  <td className="py-2 font-medium">{c.option}</td>
                  <td className="py-2 text-right">{c.cost}</td>
                  <td className="py-2 text-right text-gray-500">{c.risk}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Main component                                                     */
/* ------------------------------------------------------------------ */

export default function AnalysisView() {
  const [activeTab, setActiveTab] = useState<TabId>("risk");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Multi-Agent Analysis</h1>
        <p className="mt-1 text-sm text-gray-500">
          Specialist analyses from the three AI agents: Risk, Inventory, and Logistics
        </p>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Activity size={18} className="text-blue-500" />
            Specialist Outputs
          </h2>
        </div>

        {/* Tabs */}
        <div className="mb-4 flex gap-1 rounded-lg bg-gray-100 p-1">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex flex-1 items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                activeTab === tab.id
                  ? "bg-white text-gray-900 shadow-sm"
                  : "text-gray-500 hover:text-gray-700"
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>

        {/* Tab content */}
        <div className="mt-4">
          {activeTab === "risk" && <RiskTab />}
          {activeTab === "inventory" && <InventoryTab />}
          {activeTab === "logistics" && <LogisticsTab />}
        </div>
      </div>
    </div>
  );
}
