import React, { useState } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from "recharts";
import { usePricing } from "../hooks/usePricing";

const ELASTICITY_CURVE = Array.from({ length: 11 }, (_, i) => {
  const priceMultiple = 0.80 + i * 0.04;
  const basePrice = 4.29;
  const price = basePrice * priceMultiple;
  const elasticity = -1.8;
  const qtyChange = (priceMultiple - 1) * 100 * elasticity;
  const baseQty = 650;
  const quantity = baseQty * (1 + qtyChange / 100);
  const revenue = price * quantity;
  return {
    price: Number(price.toFixed(2)),
    quantity: Math.round(quantity),
    revenue: Math.round(revenue),
    priceLabel: `$${price.toFixed(2)}`,
  };
});

export default function PricingPanel() {
  const { optimization } = usePricing();
  const [selectedProduct, setSelectedProduct] = useState("Classic Potato Chips 10oz");

  const demo = optimization ?? {
    sku: "SNK-001",
    product_name: "Classic Potato Chips 10oz",
    current_price: 4.29,
    optimized_price: 4.19,
    expected_revenue_change_pct: 3.2,
    expected_volume_change_pct: 5.8,
    price_elasticity: -1.8,
    competitive_index: 98.5,
    price_tier: "better",
    new_margin_pct: 48.7,
    is_kvi: true,
    promo_recommendation: {
      depth_pct: 20,
      promo_price: 3.35,
      volume_uplift_pct: 36.0,
      incremental_profit: 42.5,
    },
  };

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-slate-800">Price Optimization</h2>
        <p className="text-sm text-slate-500 mt-1">
          Elasticity-driven pricing with competitive indexing and promotional analysis
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Price Recommendation Card */}
        <div className="lg:col-span-1 space-y-4">
          <div className="bg-white rounded-lg border border-slate-200 p-5">
            <h3 className="text-sm font-semibold text-slate-700 mb-3">Price Recommendation</h3>
            <p className="text-lg font-bold text-slate-800 mb-4">{selectedProduct}</p>

            <div className="space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-sm text-slate-500">Current Price</span>
                <span className="text-lg font-mono font-bold text-slate-600">${demo.current_price.toFixed(2)}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-sm text-slate-500">Optimized Price</span>
                <span className="text-lg font-mono font-bold text-emerald-600">${demo.optimized_price.toFixed(2)}</span>
              </div>
              <hr className="border-slate-200" />
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">Revenue Impact</span>
                <span className="font-medium text-emerald-600">+{demo.expected_revenue_change_pct}%</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">Volume Impact</span>
                <span className="font-medium text-blue-600">+{demo.expected_volume_change_pct}%</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">Elasticity</span>
                <span className="font-mono">{demo.price_elasticity}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">Competitive Index</span>
                <span className="font-mono">{demo.competitive_index}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">Price Tier</span>
                <span className="capitalize font-medium">{demo.price_tier}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">New Margin</span>
                <span className="font-mono">{demo.new_margin_pct}%</span>
              </div>
              {demo.is_kvi && (
                <div className="mt-2 px-3 py-2 bg-red-50 border border-red-200 rounded text-xs text-red-700">
                  KVI Item: Price change constrained to +/-2% to maintain competitive price perception.
                </div>
              )}
            </div>
          </div>

          {/* Promo Recommendation */}
          {demo.promo_recommendation && (
            <div className="bg-white rounded-lg border border-slate-200 p-5">
              <h3 className="text-sm font-semibold text-slate-700 mb-3">Promo Recommendation</h3>
              <div className="space-y-2">
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">Promo Depth</span>
                  <span className="font-bold text-orange-600">{demo.promo_recommendation.depth_pct}% off</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">Promo Price</span>
                  <span className="font-mono">${demo.promo_recommendation.promo_price.toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">Volume Uplift</span>
                  <span className="text-emerald-600">+{demo.promo_recommendation.volume_uplift_pct}%</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">Incremental Profit</span>
                  <span className="font-mono">${demo.promo_recommendation.incremental_profit.toFixed(2)}</span>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Elasticity Curve Chart */}
        <div className="lg:col-span-2 bg-white rounded-lg border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Price-Demand Elasticity Curve</h3>
          <ResponsiveContainer width="100%" height={400}>
            <LineChart data={ELASTICITY_CURVE}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="priceLabel" tick={{ fontSize: 11 }} label={{ value: "Price ($)", position: "insideBottom", offset: -5 }} />
              <YAxis yAxisId="qty" tick={{ fontSize: 11 }} label={{ value: "Weekly Units", angle: -90, position: "insideLeft" }} />
              <YAxis yAxisId="rev" orientation="right" tick={{ fontSize: 11 }} label={{ value: "Weekly Revenue ($)", angle: 90, position: "insideRight" }} />
              <Tooltip />
              <ReferenceLine yAxisId="qty" x={`$${demo.current_price.toFixed(2)}`} stroke="#ef4444" strokeDasharray="3 3" label="Current" />
              <ReferenceLine yAxisId="qty" x={`$${demo.optimized_price.toFixed(2)}`} stroke="#10b981" strokeDasharray="3 3" label="Optimal" />
              <Line yAxisId="qty" type="monotone" dataKey="quantity" stroke="#3b82f6" strokeWidth={2} dot={{ r: 3 }} name="Units" />
              <Line yAxisId="rev" type="monotone" dataKey="revenue" stroke="#f59e0b" strokeWidth={2} dot={{ r: 3 }} name="Revenue" />
            </LineChart>
          </ResponsiveContainer>
          <div className="mt-3 flex gap-4 text-xs text-slate-500">
            <div className="flex items-center gap-1">
              <div className="w-3 h-0.5 bg-blue-500" /> Units (left axis)
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-0.5 bg-amber-500" /> Revenue (right axis)
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-0.5 bg-red-500 border-dashed" /> Current price
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-0.5 bg-emerald-500 border-dashed" /> Optimal price
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
