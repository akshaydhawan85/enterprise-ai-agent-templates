import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listProducts, chatWithAgent } from "../api";
import type { Product, ChatMessage } from "../types";

export default function ForecastDashboard() {
  const [products, setProducts] = useState<Product[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [selectedProduct, setSelectedProduct] = useState<string>("");

  useEffect(() => {
    listProducts().then(setProducts).catch(console.error);
  }, []);

  const handleSend = async () => {
    if (!input.trim()) return;
    const userMsg: ChatMessage = { role: "user", content: input };
    const newMsgs = [...messages, userMsg];
    setMessages(newMsgs);
    setInput("");
    setLoading(true);

    try {
      const res = await chatWithAgent({
        messages: newMsgs.map((m) => ({ role: m.role, content: m.content })),
        product_id: selectedProduct || undefined,
      });
      setMessages([...newMsgs, { role: "assistant", content: res.reply }]);
    } catch (err: any) {
      setMessages([...newMsgs, { role: "assistant", content: `Error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Forecast Dashboard</h1>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <KPICard label="Active Products" value={products.filter((p) => p.is_active).length} />
        <KPICard label="Categories" value={new Set(products.map((p) => p.category)).size} />
        <KPICard label="Divisions" value={new Set(products.map((p) => p.division)).size} />
        <KPICard label="Avg Lead Time" value={`${Math.round(products.reduce((s, p) => s + p.lead_time_days, 0) / (products.length || 1))}d`} />
      </div>

      {/* Product Table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>
              {["SKU", "Name", "Category", "Division", "ABC", "XYZ", "Actions"].map((h) => (
                <th key={h} className="text-left px-4 py-3 font-medium text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">
            {products.map((p) => (
              <tr key={p.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-mono text-xs">{p.sku}</td>
                <td className="px-4 py-3">{p.name}</td>
                <td className="px-4 py-3">{p.category}</td>
                <td className="px-4 py-3">{p.division}</td>
                <td className="px-4 py-3"><Badge value={p.abc_class} /></td>
                <td className="px-4 py-3"><Badge value={p.xyz_class} /></td>
                <td className="px-4 py-3 flex gap-2">
                  <Link to={`/demand/${p.id}`} className="text-brand-600 hover:underline text-xs">Demand</Link>
                  <Link to={`/decomposition/${p.id}`} className="text-brand-600 hover:underline text-xs">Decompose</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Chat Section */}
      <div className="bg-white rounded-lg shadow p-4">
        <h2 className="font-semibold mb-3">AI Assistant</h2>
        <div className="mb-3">
          <select
            className="border rounded px-3 py-1 text-sm"
            value={selectedProduct}
            onChange={(e) => setSelectedProduct(e.target.value)}
          >
            <option value="">No product context</option>
            {products.map((p) => (
              <option key={p.id} value={p.id}>{p.sku} - {p.name}</option>
            ))}
          </select>
        </div>
        <div className="border rounded p-3 h-64 overflow-y-auto mb-3 space-y-2 bg-gray-50">
          {messages.map((m, i) => (
            <div key={i} className={`text-sm ${m.role === "user" ? "text-right" : "text-left"}`}>
              <span className={`inline-block px-3 py-2 rounded-lg max-w-[80%] ${
                m.role === "user" ? "bg-brand-600 text-white" : "bg-white border"
              }`}>
                {m.content}
              </span>
            </div>
          ))}
          {loading && <div className="text-sm text-gray-400">Thinking...</div>}
        </div>
        <div className="flex gap-2">
          <input
            className="flex-1 border rounded px-3 py-2 text-sm"
            placeholder="Ask about demand forecasting, inventory, promotions..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
          />
          <button onClick={handleSend} disabled={loading} className="bg-brand-600 text-white px-4 py-2 rounded text-sm hover:bg-brand-700 disabled:opacity-50">
            Send
          </button>
        </div>
      </div>
    </div>
  );
}

function KPICard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <p className="text-sm text-gray-500">{label}</p>
      <p className="text-2xl font-bold mt-1">{value}</p>
    </div>
  );
}

function Badge({ value }: { value: string | null }) {
  if (!value) return <span className="text-gray-400">--</span>;
  const colors: Record<string, string> = {
    A: "bg-green-100 text-green-800",
    B: "bg-yellow-100 text-yellow-800",
    C: "bg-red-100 text-red-800",
    X: "bg-blue-100 text-blue-800",
    Y: "bg-orange-100 text-orange-800",
    Z: "bg-purple-100 text-purple-800",
  };
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-medium ${colors[value] || "bg-gray-100"}`}>
      {value}
    </span>
  );
}
