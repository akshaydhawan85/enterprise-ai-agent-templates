import { useState } from "react";
import { estimateFees } from "../api";
import type { FeeEstimate, PermitType } from "../types";

const PERMIT_TYPES: PermitType[] = ["building", "electrical", "plumbing", "mechanical", "grading", "sign", "fence", "pool"];

export default function FeeEstimator() {
  const [permitType, setPermitType] = useState<PermitType>("building");
  const [valuation, setValuation] = useState("100000");
  const [isGov, setIsGov] = useState(false);
  const [isAffordable, setIsAffordable] = useState(false);
  const [isSolar, setIsSolar] = useState(false);
  const [estimate, setEstimate] = useState<FeeEstimate | null>(null);
  const [loading, setLoading] = useState(false);

  const handleEstimate = async () => {
    setLoading(true);
    try {
      const { data } = await estimateFees({
        permit_type: permitType,
        project_valuation: parseFloat(valuation) || 0,
        is_government: isGov,
        is_affordable_housing: isAffordable,
        is_solar: isSolar,
      });
      setEstimate(data);
    } catch {
      // handle error
    } finally {
      setLoading(false);
    }
  };

  const fmt = (n: number) => `$${n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

  return (
    <div>
      <h2 className="text-2xl font-bold text-gov-900 mb-6">Fee Estimator</h2>

      <div className="grid grid-cols-2 gap-6">
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gov-800 mb-4">Calculate Fees</h3>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Permit Type</label>
              <select value={permitType} onChange={(e) => setPermitType(e.target.value as PermitType)} className="w-full border rounded p-2 mt-1">
                {PERMIT_TYPES.map((t) => <option key={t} value={t}>{t.toUpperCase()}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Project Valuation ($)</label>
              <input type="number" value={valuation} onChange={(e) => setValuation(e.target.value)} className="w-full border rounded p-2 mt-1" />
            </div>
            <div className="space-y-2">
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={isGov} onChange={(e) => setIsGov(e.target.checked)} />
                Government project (fee waiver)
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={isAffordable} onChange={(e) => setIsAffordable(e.target.checked)} />
                Affordable housing (fee waiver)
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={isSolar} onChange={(e) => setIsSolar(e.target.checked)} />
                Solar installation (fee waiver)
              </label>
            </div>
            <button onClick={handleEstimate} disabled={loading} className="w-full px-4 py-2 bg-gov-700 text-white rounded hover:bg-gov-800 disabled:opacity-50">
              {loading ? "Calculating..." : "Calculate Fees"}
            </button>
          </div>
        </div>

        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gov-800 mb-4">Fee Breakdown</h3>
          {estimate ? (
            estimate.is_waived ? (
              <div className="bg-green-50 border border-green-200 rounded p-4">
                <p className="text-green-800 font-medium">Fees Waived</p>
                <p className="text-sm text-green-600 mt-1">{estimate.waiver_reason}</p>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="flex justify-between text-sm"><span className="text-gray-600">Building Permit Fee</span><span className="font-medium">{fmt(estimate.building_permit_fee)}</span></div>
                <div className="flex justify-between text-sm"><span className="text-gray-600">Plan Check Fee</span><span className="font-medium">{fmt(estimate.plan_check_fee)}</span></div>
                {estimate.electrical_fee > 0 && <div className="flex justify-between text-sm"><span className="text-gray-600">Electrical Fee</span><span className="font-medium">{fmt(estimate.electrical_fee)}</span></div>}
                {estimate.plumbing_fee > 0 && <div className="flex justify-between text-sm"><span className="text-gray-600">Plumbing Fee</span><span className="font-medium">{fmt(estimate.plumbing_fee)}</span></div>}
                {estimate.mechanical_fee > 0 && <div className="flex justify-between text-sm"><span className="text-gray-600">Mechanical Fee</span><span className="font-medium">{fmt(estimate.mechanical_fee)}</span></div>}
                {estimate.grading_fee > 0 && <div className="flex justify-between text-sm"><span className="text-gray-600">Grading Fee</span><span className="font-medium">{fmt(estimate.grading_fee)}</span></div>}
                <div className="flex justify-between text-sm"><span className="text-gray-600">Technology Surcharge</span><span className="font-medium">{fmt(estimate.technology_surcharge)}</span></div>
                <hr className="my-2" />
                <div className="flex justify-between text-base font-bold"><span>Total Fees</span><span className="text-gov-800">{fmt(estimate.total_fees)}</span></div>
              </div>
            )
          ) : (
            <p className="text-gray-400 text-center py-8">Enter project details and click Calculate</p>
          )}
        </div>
      </div>
    </div>
  );
}
