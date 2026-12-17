import React from "react";
import type { InfringementRisk } from "../types";

interface MatrixCell {
  product: string;
  patent: string;
  claim: number;
  risk: InfringementRisk;
  met: number;
  total: number;
}

const SAMPLE_MATRIX: MatrixCell[] = [
  { product: "Widget Pro", patent: "US10,123,456", claim: 1, risk: "high", met: 4, total: 4 },
  { product: "Widget Pro", patent: "US10,234,567", claim: 1, risk: "medium", met: 3, total: 5 },
  { product: "Widget Pro", patent: "US10,345,678", claim: 1, risk: "clear", met: 1, total: 6 },
  { product: "Widget Lite", patent: "US10,123,456", claim: 1, risk: "low", met: 2, total: 4 },
  { product: "Widget Lite", patent: "US10,234,567", claim: 1, risk: "clear", met: 1, total: 5 },
  { product: "Widget Lite", patent: "US10,345,678", claim: 1, risk: "clear", met: 0, total: 6 },
];

const RISK_BG: Record<InfringementRisk, string> = { high: "bg-red-500 text-white", medium: "bg-yellow-400", low: "bg-blue-200", clear: "bg-green-200" };

export default function FTOMatrix() {
  const products = [...new Set(SAMPLE_MATRIX.map((c) => c.product))];
  const patents = [...new Set(SAMPLE_MATRIX.map((c) => c.patent))];

  const getCell = (prod: string, pat: string) => SAMPLE_MATRIX.find((c) => c.product === prod && c.patent === pat);

  return (
    <div>
      <h1 className="mb-6 text-2xl font-bold">Freedom-to-Operate Risk Matrix</h1>

      <div className="mb-6 overflow-x-auto rounded-lg bg-white shadow">
        <table className="w-full">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left text-sm font-semibold">Product / Patent</th>
              {patents.map((p) => <th key={p} className="px-4 py-3 text-center text-sm font-semibold font-mono">{p}</th>)}
            </tr>
          </thead>
          <tbody>
            {products.map((prod) => (
              <tr key={prod} className="border-t">
                <td className="px-4 py-3 font-medium">{prod}</td>
                {patents.map((pat) => {
                  const cell = getCell(prod, pat);
                  return (
                    <td key={pat} className="px-4 py-3 text-center">
                      {cell ? (
                        <span className={`inline-block rounded px-2 py-1 text-sm font-semibold ${RISK_BG[cell.risk]}`}>
                          {cell.risk.toUpperCase()}<br /><span className="text-xs font-normal">{cell.met}/{cell.total}</span>
                        </span>
                      ) : "---"}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid grid-cols-4 gap-4">
        <div className="rounded-lg bg-red-50 p-4 text-center">
          <div className="text-2xl font-bold text-red-600">{SAMPLE_MATRIX.filter((c) => c.risk === "high").length}</div>
          <div className="text-sm text-red-600">HIGH Risk</div>
        </div>
        <div className="rounded-lg bg-yellow-50 p-4 text-center">
          <div className="text-2xl font-bold text-yellow-600">{SAMPLE_MATRIX.filter((c) => c.risk === "medium").length}</div>
          <div className="text-sm text-yellow-600">MEDIUM Risk</div>
        </div>
        <div className="rounded-lg bg-blue-50 p-4 text-center">
          <div className="text-2xl font-bold text-blue-600">{SAMPLE_MATRIX.filter((c) => c.risk === "low").length}</div>
          <div className="text-sm text-blue-600">LOW Risk</div>
        </div>
        <div className="rounded-lg bg-green-50 p-4 text-center">
          <div className="text-2xl font-bold text-green-600">{SAMPLE_MATRIX.filter((c) => c.risk === "clear").length}</div>
          <div className="text-sm text-green-600">CLEAR</div>
        </div>
      </div>

      <div className="mt-6 rounded-lg bg-white p-4 shadow">
        <h3 className="mb-2 font-semibold">Legend</h3>
        <div className="grid grid-cols-2 gap-2 text-sm">
          <div><span className="inline-block w-3 h-3 rounded bg-red-500 mr-1"></span> HIGH: Literal infringement likely - all elements met</div>
          <div><span className="inline-block w-3 h-3 rounded bg-yellow-400 mr-1"></span> MEDIUM: Possible under Doctrine of Equivalents</div>
          <div><span className="inline-block w-3 h-3 rounded bg-blue-200 mr-1"></span> LOW: Design-around possible, partial overlap</div>
          <div><span className="inline-block w-3 h-3 rounded bg-green-200 mr-1"></span> CLEAR: No meaningful overlap with claim elements</div>
        </div>
      </div>
    </div>
  );
}
