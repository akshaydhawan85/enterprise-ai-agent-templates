import React from 'react';

const BENEFITS = [
  { program: 'SNAP', amount: 535, type: 'EBT card', detail: 'Max allotment $768 - 30% net income ($233)' },
  { program: 'Medicaid', amount: 0, type: 'Full coverage', detail: 'Adult expansion - essential health benefits' },
  { program: 'TANF', amount: 280, type: 'Cash grant', detail: 'State grant $403 - countable income. 57 months remaining.' },
  { program: 'LIHEAP', amount: 350, type: 'One-time (annual)', detail: 'Heating season assistance, natural gas' },
  { program: 'WIC', amount: 90, type: 'Food packages', detail: '2 child packages ($40 each) + 1 pregnant ($50 value estimated)' },
];

const PROGRAM_COLORS: Record<string, string> = {
  SNAP: 'bg-orange-500',
  Medicaid: 'bg-blue-500',
  TANF: 'bg-purple-500',
  LIHEAP: 'bg-yellow-500',
  WIC: 'bg-pink-500',
  Housing: 'bg-green-500',
};

export default function BenefitSummary() {
  const totalMonthly = BENEFITS.filter((b) => b.type !== 'One-time (annual)').reduce((s, b) => s + b.amount, 0);

  return (
    <div>
      <h2 className="text-2xl font-bold mb-2">Benefit Summary</h2>
      <p className="text-gray-500 mb-6">Estimated monthly benefits across all approved programs.</p>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-5 col-span-1">
          <p className="text-sm text-gray-500">Monthly Cash/EBT</p>
          <p className="text-3xl font-bold text-green-600">${totalMonthly.toFixed(2)}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5 col-span-1">
          <p className="text-sm text-gray-500">Annual Estimate</p>
          <p className="text-3xl font-bold text-primary-500">${(totalMonthly * 12 + 350).toFixed(0)}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5 col-span-1">
          <p className="text-sm text-gray-500">Programs Approved</p>
          <p className="text-3xl font-bold">{BENEFITS.length}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5 col-span-1">
          <p className="text-sm text-gray-500">Health Coverage</p>
          <p className="text-3xl font-bold text-blue-500">Active</p>
        </div>
      </div>

      <div className="space-y-3">
        {BENEFITS.map((b) => (
          <div key={b.program} className="bg-white rounded-lg shadow p-5 flex items-center gap-4">
            <div className={`w-3 h-12 rounded-full ${PROGRAM_COLORS[b.program] || 'bg-gray-400'}`} />
            <div className="flex-1">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-lg">{b.program}</h3>
                <div className="text-right">
                  {b.amount > 0 ? (
                    <p className="text-xl font-bold text-green-600">${b.amount.toFixed(2)}</p>
                  ) : (
                    <p className="text-xl font-bold text-blue-600">Coverage</p>
                  )}
                  <p className="text-xs text-gray-500">{b.type}</p>
                </div>
              </div>
              <p className="text-sm text-gray-600 mt-1">{b.detail}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
