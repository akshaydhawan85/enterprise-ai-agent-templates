import React from 'react';
import type { IncomeBreakdown } from '../types';

const SAMPLE: IncomeBreakdown = {
  total_earned: 1500, total_unearned: 300, total_excluded: 0, gross_income: 1800,
  earned_income_deduction: 300, standard_deduction: 198, dependent_care_deduction: 200,
  medical_deduction: 0, excess_shelter_deduction: 250, child_support_deduction: 0,
  total_deductions: 948, net_income: 852,
};

function Row({ label, value, bold, indent }: { label: string; value: number; bold?: boolean; indent?: boolean }) {
  return (
    <div className={`flex justify-between py-2 ${bold ? 'font-bold border-t-2 border-gray-300 pt-3' : ''} ${indent ? 'pl-6' : ''}`}>
      <span className={indent ? 'text-gray-600' : ''}>{label}</span>
      <span className={`tabular-nums ${value < 0 ? 'text-red-600' : ''}`}>${Math.abs(value).toFixed(2)}</span>
    </div>
  );
}

export default function IncomeWorksheet() {
  const b = SAMPLE;
  return (
    <div>
      <h2 className="text-2xl font-bold mb-2">Income Worksheet</h2>
      <p className="text-gray-500 mb-6">SNAP income calculation methodology with all applicable deductions.</p>

      <div className="max-w-2xl bg-white rounded-lg shadow p-6 space-y-1">
        <h3 className="font-semibold text-lg mb-3">Gross Income</h3>
        <Row label="Earned Income (wages, salary, self-employment)" value={b.total_earned} indent />
        <Row label="Unearned Income (SSI, SSDI, pensions, etc.)" value={b.total_unearned} indent />
        <Row label="Excluded Income (TANF lump, LIHEAP, loans)" value={b.total_excluded} indent />
        <Row label="Gross Countable Income" value={b.gross_income} bold />

        <h3 className="font-semibold text-lg mt-6 mb-3">Deductions</h3>
        <Row label="20% Earned Income Deduction" value={-b.earned_income_deduction} indent />
        <Row label="Standard Deduction" value={-b.standard_deduction} indent />
        <Row label="Dependent Care Deduction" value={-b.dependent_care_deduction} indent />
        <Row label="Medical Deduction (elderly/disabled)" value={-b.medical_deduction} indent />
        <Row label="Excess Shelter Deduction" value={-b.excess_shelter_deduction} indent />
        <Row label="Child Support Paid" value={-b.child_support_deduction} indent />
        <Row label="Total Deductions" value={-b.total_deductions} bold />

        <div className="mt-4 pt-4 border-t-4 border-primary-500">
          <Row label="Net Income" value={b.net_income} bold />
        </div>

        <div className="mt-6 bg-blue-50 rounded p-4 text-sm text-blue-800">
          <p className="font-semibold mb-1">SNAP Benefit Calculation:</p>
          <p>Maximum Allotment (HH size 3): $768</p>
          <p>Less 30% of Net Income: -${(b.net_income * 0.3).toFixed(2)}</p>
          <p className="font-bold mt-1">Estimated Monthly SNAP: ${(768 - b.net_income * 0.3).toFixed(2)}</p>
        </div>
      </div>
    </div>
  );
}
