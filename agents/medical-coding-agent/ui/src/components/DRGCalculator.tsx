import { useState } from 'react';

interface DRGCalcResult {
  drg: string; description: string; weight: number; gmlos: number; tier: string; surgical: boolean;
}

const DRG_LOOKUP: Record<string, DRGCalcResult> = {
  'I50.9': { drg: '293', description: 'Heart failure & shock w/o CC/MCC', weight: 0.6862, gmlos: 2.6, tier: 'NonCC', surgical: false },
  'I50.21': { drg: '291', description: 'Heart failure & shock w MCC', weight: 1.5371, gmlos: 4.7, tier: 'MCC', surgical: false },
  'J18.9': { drg: '195', description: 'Simple pneumonia w/o CC/MCC', weight: 0.6675, gmlos: 2.6, tier: 'NonCC', surgical: false },
  'K35.80|44970': { drg: '343', description: 'Appendectomy w/o complicated PDx w/o CC/MCC', weight: 1.1688, gmlos: 1.6, tier: 'NonCC', surgical: true },
  'M17.11|27447': { drg: '470', description: 'Major joint replacement w/o MCC', weight: 1.9058, gmlos: 2.1, tier: 'NonCC', surgical: true },
};

export default function DRGCalculator() {
  const [principalDx, setPrincipalDx] = useState('');
  const [secondaryDx, setSecondaryDx] = useState('');
  const [procedures, setProcedures] = useState('');
  const [result, setResult] = useState<DRGCalcResult | null>(null);

  const calculate = () => {
    const key1 = `${principalDx}|${procedures}`;
    const key2 = principalDx;
    const found = DRG_LOOKUP[key1] || DRG_LOOKUP[key2];
    if (found) {
      setResult(found);
    } else {
      setResult({ drg: '999', description: 'Ungroupable - codes not in demo dataset', weight: 0, gmlos: 0, tier: 'N/A', surgical: false });
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">Interactive DRG Calculator</h2>
        <p className="text-sm text-gray-500 mb-6">Enter diagnosis and procedure codes to calculate the MS-DRG assignment with what-if analysis.</p>

        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Principal Diagnosis (ICD-10-CM)</label>
            <input type="text" value={principalDx} onChange={(e) => setPrincipalDx(e.target.value)}
              placeholder="e.g., I50.21, J18.9, K35.80, M17.11"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-primary-500" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Secondary Diagnoses (comma-separated)</label>
            <input type="text" value={secondaryDx} onChange={(e) => setSecondaryDx(e.target.value)}
              placeholder="e.g., I10, E11.9, E66.01"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-primary-500" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Procedure Codes (comma-separated)</label>
            <input type="text" value={procedures} onChange={(e) => setProcedures(e.target.value)}
              placeholder="e.g., 27447, 44970"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-primary-500" />
          </div>
          <button onClick={calculate} className="px-6 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 text-sm font-medium">
            Calculate DRG
          </button>
        </div>
      </div>

      {result && (
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h3 className="font-semibold text-gray-800 mb-4">DRG Assignment Result</h3>
          <div className="grid grid-cols-2 gap-6">
            <div className="bg-primary-50 rounded-lg p-4 text-center">
              <div className="text-3xl font-bold text-primary-800 font-mono">{result.drg}</div>
              <div className="text-sm text-primary-600 mt-1">MS-DRG</div>
            </div>
            <div className="bg-gray-50 rounded-lg p-4 text-center">
              <div className="text-3xl font-bold text-gray-800">{result.weight.toFixed(4)}</div>
              <div className="text-sm text-gray-500 mt-1">Relative Weight</div>
            </div>
            <div className="col-span-2 bg-gray-50 rounded-lg p-4">
              <div className="text-sm text-gray-700 font-medium">{result.description}</div>
              <div className="grid grid-cols-3 gap-4 mt-3 text-sm">
                <div><span className="text-gray-500">GMLOS:</span> <span className="font-medium">{result.gmlos} days</span></div>
                <div><span className="text-gray-500">CC/MCC Tier:</span> <span className="font-medium">{result.tier}</span></div>
                <div><span className="text-gray-500">Partition:</span> <span className="font-medium">{result.surgical ? 'Surgical' : 'Medical'}</span></div>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="bg-blue-50 rounded-xl border border-blue-200 p-4 text-sm text-blue-800">
        <strong>Demo data available:</strong> Try principal Dx codes I50.9, I50.21, J18.9, K35.80 (with 44970), or M17.11 (with 27447).
      </div>
    </div>
  );
}
