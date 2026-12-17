import React from 'react';

const SAMPLE_MEMBERS = [
  { name: 'Maria Garcia', relationship: 'Self', dob: '1988-03-15', programs: { SNAP: true, Medicaid: true, TANF: true }, notes: 'Head of household' },
  { name: 'Sofia Garcia', relationship: 'Child', dob: '2018-07-22', programs: { SNAP: true, Medicaid: true, TANF: true, WIC: true }, notes: 'Under 5 - WIC eligible' },
  { name: 'Diego Garcia', relationship: 'Child', dob: '2020-11-05', programs: { SNAP: true, Medicaid: true, TANF: true, WIC: true }, notes: 'Under 5 - WIC eligible' },
];

const PROGRAMS = ['SNAP', 'Medicaid', 'TANF', 'Housing', 'LIHEAP', 'WIC'];

export default function HouseholdComposition() {
  return (
    <div>
      <h2 className="text-2xl font-bold mb-2">Household Composition</h2>
      <p className="text-gray-500 mb-6">Household membership varies by program. Green = included, gray = excluded.</p>

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-3 font-medium">Member</th>
              <th className="text-left px-4 py-3 font-medium">Relationship</th>
              <th className="text-left px-4 py-3 font-medium">DOB</th>
              {PROGRAMS.map((p) => (
                <th key={p} className="text-center px-3 py-3 font-medium">{p}</th>
              ))}
              <th className="text-left px-4 py-3 font-medium">Notes</th>
            </tr>
          </thead>
          <tbody>
            {SAMPLE_MEMBERS.map((m, i) => (
              <tr key={i} className="border-t">
                <td className="px-4 py-3 font-medium">{m.name}</td>
                <td className="px-4 py-3">{m.relationship}</td>
                <td className="px-4 py-3">{m.dob}</td>
                {PROGRAMS.map((p) => (
                  <td key={p} className="text-center px-3 py-3">
                    {(m.programs as Record<string, boolean>)[p] ? (
                      <span className="inline-block w-6 h-6 rounded-full bg-green-200 text-green-800 text-xs leading-6">Y</span>
                    ) : (
                      <span className="inline-block w-6 h-6 rounded-full bg-gray-100 text-gray-400 text-xs leading-6">-</span>
                    )}
                  </td>
                ))}
                <td className="px-4 py-3 text-gray-500 text-xs">{m.notes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-6 grid grid-cols-3 gap-4">
        {['SNAP', 'Medicaid', 'TANF'].map((prog) => (
          <div key={prog} className="bg-white rounded-lg shadow p-4">
            <h4 className="font-semibold mb-2">{prog} Household</h4>
            <p className="text-2xl font-bold text-primary-500">{SAMPLE_MEMBERS.filter((m) => (m.programs as Record<string, boolean>)[prog]).length} members</p>
            <p className="text-xs text-gray-500 mt-1">
              {prog === 'SNAP' && 'Purchase & prepare meals together'}
              {prog === 'Medicaid' && 'Tax filing unit (MAGI)'}
              {prog === 'TANF' && 'Parent(s) + minor children'}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
