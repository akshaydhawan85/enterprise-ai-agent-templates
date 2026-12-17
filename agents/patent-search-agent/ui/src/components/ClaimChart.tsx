import React from "react";
import type { ClaimChartData, ElementMapping, InfringementRisk } from "../types";

const RISK_COLORS: Record<InfringementRisk, string> = {
  high: "bg-red-100 text-red-800 border-red-300",
  medium: "bg-yellow-100 text-yellow-800 border-yellow-300",
  low: "bg-blue-100 text-blue-800 border-blue-300",
  clear: "bg-green-100 text-green-800 border-green-300",
};

const SAMPLE_CHART: ClaimChartData = {
  patent_number: "US10,123,456",
  claim_number: 1,
  risk_level: "medium",
  element_mappings: [
    { claim_element: "A method for processing data comprising:", product_feature: "Data Processing Module", literal_match: true, doe_match: false, confidence: 0.85 },
    { claim_element: "receiving input signals from a sensor array", product_feature: "Sensor Interface", literal_match: true, doe_match: false, confidence: 0.78 },
    { claim_element: "applying a neural network model to classify the signals", product_feature: "ML Classification Engine", literal_match: false, doe_match: true, confidence: 0.62 },
    { claim_element: "outputting a control signal based on the classification", product_feature: "Control Output Module", literal_match: true, doe_match: false, confidence: 0.91 },
  ],
};

export default function ClaimChart() {
  const chart = SAMPLE_CHART;

  return (
    <div>
      <h1 className="mb-6 text-2xl font-bold">Claim Chart Analysis</h1>

      <div className={`mb-6 rounded-lg border p-4 ${RISK_COLORS[chart.risk_level]}`}>
        <div className="flex items-center justify-between">
          <div>
            <span className="font-mono">{chart.patent_number}</span> - Claim {chart.claim_number}
          </div>
          <span className="rounded-full px-3 py-1 text-sm font-semibold uppercase">{chart.risk_level} Risk</span>
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg bg-white shadow">
        <table className="w-full">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left text-sm font-semibold">#</th>
              <th className="px-4 py-3 text-left text-sm font-semibold">Claim Element</th>
              <th className="px-4 py-3 text-left text-sm font-semibold">Product Feature</th>
              <th className="px-4 py-3 text-center text-sm font-semibold">Literal</th>
              <th className="px-4 py-3 text-center text-sm font-semibold">DOE</th>
              <th className="px-4 py-3 text-center text-sm font-semibold">Confidence</th>
            </tr>
          </thead>
          <tbody>
            {chart.element_mappings.map((m: ElementMapping, i: number) => (
              <tr key={i} className="border-t hover:bg-gray-50">
                <td className="px-4 py-3 text-sm text-gray-500">{i + 1}</td>
                <td className="px-4 py-3 text-sm">{m.claim_element}</td>
                <td className="px-4 py-3 text-sm font-medium text-patent-600">{m.product_feature || "---"}</td>
                <td className="px-4 py-3 text-center">{m.literal_match ? <span className="text-red-600 font-bold">YES</span> : <span className="text-gray-300">No</span>}</td>
                <td className="px-4 py-3 text-center">{m.doe_match ? <span className="text-yellow-600 font-bold">YES</span> : <span className="text-gray-300">No</span>}</td>
                <td className="px-4 py-3 text-center">
                  <div className="mx-auto h-2 w-16 rounded-full bg-gray-200">
                    <div className="h-2 rounded-full bg-patent-500" style={{ width: `${m.confidence * 100}%` }} />
                  </div>
                  <span className="text-xs text-gray-400">{(m.confidence * 100).toFixed(0)}%</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-6 grid grid-cols-3 gap-4">
        <div className="rounded-lg bg-white p-4 shadow">
          <h3 className="font-semibold text-red-700">Literal Matches</h3>
          <p className="text-3xl font-bold">{chart.element_mappings.filter((m) => m.literal_match).length}/{chart.element_mappings.length}</p>
        </div>
        <div className="rounded-lg bg-white p-4 shadow">
          <h3 className="font-semibold text-yellow-700">DOE Matches</h3>
          <p className="text-3xl font-bold">{chart.element_mappings.filter((m) => m.doe_match).length}/{chart.element_mappings.length}</p>
        </div>
        <div className="rounded-lg bg-white p-4 shadow">
          <h3 className="font-semibold text-gray-700">Unmatched</h3>
          <p className="text-3xl font-bold">{chart.element_mappings.filter((m) => !m.literal_match && !m.doe_match).length}/{chart.element_mappings.length}</p>
        </div>
      </div>
    </div>
  );
}
