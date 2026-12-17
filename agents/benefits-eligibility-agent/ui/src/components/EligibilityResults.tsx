import React from 'react';
import type { ProgramEligibilityResult } from '../types';

const SAMPLE_RESULTS: ProgramEligibilityResult[] = [
  { program: 'SNAP', is_eligible: true, denial_reasons: [], monthly_benefit_amount: 535, household_size_used: 3, gross_income_monthly: 1800, net_income_monthly: 1100, income_limit_used: 2796.33, is_categorically_eligible: false },
  { program: 'Medicaid', is_eligible: true, denial_reasons: [], monthly_benefit_amount: 0, household_size_used: 3, gross_income_monthly: 1800, income_limit_used: 3068, is_categorically_eligible: false, coverage_group: 'adult_expansion' },
  { program: 'TANF', is_eligible: true, denial_reasons: [], monthly_benefit_amount: 280, household_size_used: 3, gross_income_monthly: 1800, income_limit_used: 1076.67, is_categorically_eligible: false },
  { program: 'LIHEAP', is_eligible: true, denial_reasons: [], monthly_benefit_amount: 350, household_size_used: 3, gross_income_monthly: 1800, income_limit_used: 3232.50, is_categorically_eligible: false },
  { program: 'WIC', is_eligible: true, denial_reasons: [], monthly_benefit_amount: 90, household_size_used: 3, gross_income_monthly: 1800, income_limit_used: 3981.75, is_categorically_eligible: true },
  { program: 'Housing', is_eligible: false, denial_reasons: ['Waitlist required'], household_size_used: 3, gross_income_monthly: 1800, income_limit_used: 2500, is_categorically_eligible: false },
];

export default function EligibilityResults() {
  return (
    <div>
      <h2 className="text-2xl font-bold mb-2">Eligibility Results</h2>
      <p className="text-gray-500 mb-6">Multi-program screening results for the current application.</p>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {SAMPLE_RESULTS.map((r) => (
          <div key={r.program} className={`rounded-lg border-2 p-5 ${r.is_eligible ? 'border-green-300 bg-green-50' : 'border-red-200 bg-red-50'}`}>
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-lg font-semibold">{r.program}</h3>
              <span className={`px-3 py-1 rounded-full text-xs font-bold ${r.is_eligible ? 'bg-green-200 text-green-800' : 'bg-red-200 text-red-800'}`}>
                {r.is_eligible ? 'ELIGIBLE' : 'INELIGIBLE'}
              </span>
            </div>
            {r.monthly_benefit_amount !== undefined && r.monthly_benefit_amount > 0 && (
              <div className="text-2xl font-bold text-green-700 mb-2">
                ${r.monthly_benefit_amount.toFixed(2)}/mo
              </div>
            )}
            {r.coverage_group && (
              <div className="text-sm text-gray-600 mb-2">Coverage: {r.coverage_group.replace('_', ' ')}</div>
            )}
            {r.is_categorically_eligible && (
              <div className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded inline-block mb-2">Categorically Eligible</div>
            )}
            <div className="text-sm text-gray-600 space-y-1 mt-3 pt-3 border-t">
              <div className="flex justify-between">
                <span>Household Size:</span><span>{r.household_size_used}</span>
              </div>
              <div className="flex justify-between">
                <span>Gross Income:</span><span>${r.gross_income_monthly.toFixed(0)}</span>
              </div>
              <div className="flex justify-between">
                <span>Income Limit:</span><span>${r.income_limit_used.toFixed(0)}</span>
              </div>
            </div>
            {r.denial_reasons.length > 0 && (
              <div className="mt-3 pt-3 border-t">
                <p className="text-sm font-medium text-red-700">Denial Reasons:</p>
                <ul className="text-sm text-red-600 list-disc list-inside">
                  {r.denial_reasons.map((d, i) => <li key={i}>{d}</li>)}
                </ul>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
