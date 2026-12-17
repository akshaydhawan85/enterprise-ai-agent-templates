import React, { useEffect, useState } from "react";
import { fetchPerformanceMetrics, chatWithAgent } from "../api";
import type { AgentMessage, PerformanceMetric, Store } from "../types";

interface Props {
  storeId: string;
  store: Store;
}

function KpiCard({ label, value, subtext, color }: { label: string; value: string; subtext?: string; color: string }) {
  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
      <p className="text-sm text-gray-500 mb-1">{label}</p>
      <p className={`text-2xl font-bold ${color}`}>{value}</p>
      {subtext && <p className="text-xs text-gray-400 mt-1">{subtext}</p>}
    </div>
  );
}

export function StoreDashboard({ storeId, store }: Props) {
  const [metrics, setMetrics] = useState<PerformanceMetric[]>([]);
  const [loading, setLoading] = useState(true);
  const [agentMessages, setAgentMessages] = useState<AgentMessage[]>([]);
  const [agentInput, setAgentInput] = useState("");
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [agentLoading, setAgentLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    fetchPerformanceMetrics(storeId)
      .then(setMetrics)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [storeId]);

  const sendMessage = async () => {
    if (!agentInput.trim() || agentLoading) return;
    const userMsg: AgentMessage = { role: "user", content: agentInput, timestamp: new Date() };
    setAgentMessages((prev) => [...prev, userMsg]);
    setAgentInput("");
    setAgentLoading(true);

    try {
      const response = await chatWithAgent(agentInput, storeId, conversationId);
      setConversationId(response.conversation_id);
      const assistantMsg: AgentMessage = {
        role: "assistant",
        content: response.reply,
        tool_calls: response.tool_calls,
        timestamp: new Date(),
      };
      setAgentMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      setAgentMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Error: ${err.message}`, timestamp: new Date() },
      ]);
    } finally {
      setAgentLoading(false);
    }
  };

  // Compute summary KPIs from recent metrics
  const recent = metrics.slice(0, 7);
  const totalSales = recent.reduce((sum, m) => sum + m.net_sales, 0);
  const totalTraffic = recent.reduce((sum, m) => sum + m.traffic_count, 0);
  const totalTransactions = recent.reduce((sum, m) => sum + m.transaction_count, 0);
  const totalLaborCost = recent.reduce((sum, m) => sum + m.labor_cost, 0);
  const totalShrinkage = recent.reduce((sum, m) => sum + m.shrinkage_amount, 0);
  const conversionRate = totalTraffic > 0 ? (totalTransactions / totalTraffic) * 100 : 0;
  const laborPct = totalSales > 0 ? (totalLaborCost / totalSales) * 100 : 0;
  const shrinkPct = totalSales > 0 ? (totalShrinkage / totalSales) * 100 : 0;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-gray-900">
          {store.name} (#{store.store_number})
        </h2>
        <p className="text-sm text-gray-500">
          {store.city}, {store.state} | {store.district} District | {store.region} Region |{" "}
          {store.square_footage.toLocaleString()} sqft
        </p>
      </div>

      {loading ? (
        <p className="text-gray-400">Loading metrics...</p>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
            <KpiCard label="7-Day Sales" value={`$${totalSales.toLocaleString(undefined, { maximumFractionDigits: 0 })}`} color="text-gray-900" />
            <KpiCard label="Traffic" value={totalTraffic.toLocaleString()} subtext="Last 7 days" color="text-gray-900" />
            <KpiCard label="Conversion" value={`${conversionRate.toFixed(1)}%`} subtext="Target: 25%" color={conversionRate >= 25 ? "text-green-600" : "text-amber-600"} />
            <KpiCard label="Labor %" value={`${laborPct.toFixed(1)}%`} subtext={`Target: ${store.labor_budget_pct}%`} color={laborPct <= store.labor_budget_pct ? "text-green-600" : "text-red-600"} />
            <KpiCard label="Shrinkage %" value={`${shrinkPct.toFixed(2)}%`} subtext={`Target: ${store.shrinkage_target_pct}%`} color={shrinkPct <= store.shrinkage_target_pct ? "text-green-600" : "text-red-600"} />
            <KpiCard label="Transactions" value={totalTransactions.toLocaleString()} subtext="Last 7 days" color="text-gray-900" />
          </div>

          {/* Daily sales table */}
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-200">
              <h3 className="font-medium text-gray-900">Recent Daily Performance</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-2 text-left text-gray-500 font-medium">Date</th>
                    <th className="px-4 py-2 text-right text-gray-500 font-medium">Net Sales</th>
                    <th className="px-4 py-2 text-right text-gray-500 font-medium">Traffic</th>
                    <th className="px-4 py-2 text-right text-gray-500 font-medium">Conv %</th>
                    <th className="px-4 py-2 text-right text-gray-500 font-medium">Labor %</th>
                    <th className="px-4 py-2 text-right text-gray-500 font-medium">CSAT</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.map((m) => {
                    const conv = m.traffic_count > 0 ? (m.transaction_count / m.traffic_count) * 100 : 0;
                    const lp = m.net_sales > 0 ? (m.labor_cost / m.net_sales) * 100 : 0;
                    return (
                      <tr key={m.id} className="border-t border-gray-100 hover:bg-gray-50">
                        <td className="px-4 py-2 text-gray-900">{m.metric_date}</td>
                        <td className="px-4 py-2 text-right">${m.net_sales.toLocaleString()}</td>
                        <td className="px-4 py-2 text-right">{m.traffic_count.toLocaleString()}</td>
                        <td className="px-4 py-2 text-right">{conv.toFixed(1)}%</td>
                        <td className="px-4 py-2 text-right">{lp.toFixed(1)}%</td>
                        <td className="px-4 py-2 text-right">{m.csat_score ?? "-"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* AI Agent Chat */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-4 py-3 border-b border-gray-200">
          <h3 className="font-medium text-gray-900">AI Operations Assistant</h3>
          <p className="text-xs text-gray-400">Ask about scheduling, inventory, shrinkage, performance, or tasks</p>
        </div>
        <div className="p-4 h-64 overflow-y-auto space-y-3">
          {agentMessages.length === 0 && (
            <p className="text-gray-400 text-sm italic">
              Try: "What's our shrinkage trend?" or "Generate next week's schedule"
            </p>
          )}
          {agentMessages.map((msg, i) => (
            <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[80%] px-3 py-2 rounded-lg text-sm ${
                  msg.role === "user" ? "bg-primary-600 text-white" : "bg-gray-100 text-gray-900"
                }`}
              >
                <p className="whitespace-pre-wrap">{msg.content}</p>
                {msg.tool_calls && msg.tool_calls.length > 0 && (
                  <div className="mt-1 text-xs opacity-70">
                    Tools used: {msg.tool_calls.map((tc) => tc.tool).join(", ")}
                  </div>
                )}
              </div>
            </div>
          ))}
          {agentLoading && (
            <div className="flex justify-start">
              <div className="bg-gray-100 px-3 py-2 rounded-lg text-sm text-gray-500">Thinking...</div>
            </div>
          )}
        </div>
        <div className="px-4 py-3 border-t border-gray-200 flex gap-2">
          <input
            type="text"
            value={agentInput}
            onChange={(e) => setAgentInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendMessage()}
            placeholder="Ask the AI agent..."
            className="flex-1 px-3 py-2 border border-gray-300 rounded-md text-sm focus:ring-primary-500 focus:border-primary-500"
          />
          <button
            onClick={sendMessage}
            disabled={agentLoading}
            className="px-4 py-2 bg-primary-600 text-white rounded-md text-sm hover:bg-primary-700 disabled:opacity-50"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
