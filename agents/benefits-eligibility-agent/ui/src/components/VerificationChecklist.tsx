import React, { useState } from 'react';

const VERIFICATIONS = [
  { type: 'identity', description: 'Verify applicant identity', status: 'verified', method: 'paper', docs: ["Driver's license"], priority: 1, mandatory: true },
  { type: 'ssn', description: 'Verify SSN for all members', status: 'verified', method: 'electronic', docs: ['SSA SVES/SOLQ'], priority: 1, mandatory: true },
  { type: 'citizenship', description: 'Verify US citizenship', status: 'verified', method: 'paper', docs: ['Birth certificate'], priority: 2, mandatory: true },
  { type: 'income', description: 'Verify all income sources', status: 'submitted', method: 'paper', docs: ['Pay stubs (4 consecutive)'], priority: 1, mandatory: true },
  { type: 'residency', description: 'Verify state residency', status: 'required', method: null, docs: [], priority: 2, mandatory: true },
  { type: 'household', description: 'Verify household composition', status: 'required', method: null, docs: [], priority: 2, mandatory: true },
  { type: 'shelter_costs', description: 'Verify shelter/utility costs', status: 'waived', method: null, docs: [], priority: 3, mandatory: false },
  { type: 'resources', description: 'Verify countable resources', status: 'required', method: null, docs: [], priority: 2, mandatory: true },
];

const STATUS_STYLES: Record<string, string> = {
  verified: 'bg-green-100 text-green-800',
  submitted: 'bg-yellow-100 text-yellow-800',
  required: 'bg-red-100 text-red-800',
  waived: 'bg-gray-100 text-gray-600',
  failed: 'bg-red-200 text-red-900',
};

export default function VerificationChecklist() {
  const mandatory = VERIFICATIONS.filter((v) => v.mandatory);
  const verified = mandatory.filter((v) => v.status === 'verified' || v.status === 'waived').length;

  return (
    <div>
      <h2 className="text-2xl font-bold mb-2">Verification Checklist</h2>
      <p className="text-gray-500 mb-6">Track required documents and verification status.</p>

      <div className="flex gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-4 flex-1 text-center">
          <p className="text-3xl font-bold text-primary-500">{verified}/{mandatory.length}</p>
          <p className="text-sm text-gray-500">Mandatory Verified</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4 flex-1 text-center">
          <p className="text-3xl font-bold text-yellow-500">{mandatory.filter((v) => v.status === 'submitted').length}</p>
          <p className="text-sm text-gray-500">Pending Review</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4 flex-1 text-center">
          <p className="text-3xl font-bold text-red-500">{mandatory.filter((v) => v.status === 'required').length}</p>
          <p className="text-sm text-gray-500">Still Needed</p>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow">
        {VERIFICATIONS.map((v, i) => (
          <div key={v.type} className={`flex items-center gap-4 p-4 ${i > 0 ? 'border-t' : ''}`}>
            <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm ${
              v.status === 'verified' ? 'bg-green-200 text-green-800' :
              v.status === 'submitted' ? 'bg-yellow-200 text-yellow-800' :
              v.status === 'waived' ? 'bg-gray-200 text-gray-600' :
              'bg-red-200 text-red-800'
            }`}>
              {v.status === 'verified' ? '\u2713' : v.status === 'waived' ? '-' : v.priority}
            </div>
            <div className="flex-1">
              <p className="font-medium">{v.description}</p>
              <p className="text-xs text-gray-500">
                {v.mandatory ? 'Mandatory' : 'Optional'} | Priority {v.priority}
                {v.method && ` | Method: ${v.method}`}
                {v.docs.length > 0 && ` | ${v.docs.join(', ')}`}
              </p>
            </div>
            <span className={`px-3 py-1 rounded-full text-xs font-medium ${STATUS_STYLES[v.status]}`}>
              {v.status.toUpperCase()}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
