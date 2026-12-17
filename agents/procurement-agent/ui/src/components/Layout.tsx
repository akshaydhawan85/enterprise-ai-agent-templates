import React, { useState } from "react";
import { chat } from "../api";
import type { ChatMessage } from "../types";

const NAV_ITEMS = [
  { key: "spend", label: "Spend Dashboard" },
  { key: "vendors", label: "Vendor Scorecard" },
  { key: "rfps", label: "RFP Workbench" },
  { key: "proposals", label: "Proposal Comparison" },
  { key: "pricing", label: "Price Analysis" },
  { key: "risk", label: "Risk Heatmap" },
  { key: "orders", label: "Order Optimizer" },
  { key: "savings", label: "Savings Tracker" },
  { key: "audit", label: "Audit Log" },
] as const;

interface Props {
  currentView: string;
  onNavigate: (view: any) => void;
  children: React.ReactNode;
}

export default function Layout({ currentView, onNavigate, children }: Props) {
  const [chatOpen, setChatOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const sendMessage = async () => {
    if (!input.trim() || loading) return;
    const userMsg: ChatMessage = { role: "user", content: input };
    const history = [...messages, userMsg];
    setMessages(history);
    setInput("");
    setLoading(true);
    try {
      const res = await chat(input, messages);
      setMessages([...history, { role: "assistant", content: res.reply }]);
    } catch (e: any) {
      setMessages([...history, { role: "assistant", content: `Error: ${e.message}` }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-900 text-white flex flex-col shrink-0">
        <div className="p-4 border-b border-gray-700">
          <h1 className="text-lg font-bold">Procurement AI</h1>
          <p className="text-xs text-gray-400 mt-1">Intelligent Sourcing Platform</p>
        </div>
        <nav className="flex-1 overflow-y-auto py-2">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => onNavigate(item.key)}
              className={`w-full text-left px-4 py-2.5 text-sm transition-colors ${
                currentView === item.key
                  ? "bg-primary-700 text-white"
                  : "text-gray-300 hover:bg-gray-800 hover:text-white"
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <div className="p-4 border-t border-gray-700">
          <button
            onClick={() => setChatOpen(!chatOpen)}
            className="w-full py-2 px-4 bg-primary-600 hover:bg-primary-700 rounded text-sm font-medium transition-colors"
          >
            {chatOpen ? "Close AI Chat" : "Open AI Chat"}
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto p-6">{children}</main>

      {/* Chat panel */}
      {chatOpen && (
        <aside className="w-96 bg-white border-l border-gray-200 flex flex-col shrink-0">
          <div className="p-4 border-b bg-primary-50">
            <h2 className="font-semibold text-primary-900">Procurement AI Assistant</h2>
            <p className="text-xs text-primary-600 mt-0.5">
              Ask about vendors, spend, pricing, risk, or strategy
            </p>
          </div>
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {messages.length === 0 && (
              <p className="text-sm text-gray-400 italic">
                Start a conversation with the procurement AI agent...
              </p>
            )}
            {messages.map((msg, i) => (
              <div
                key={i}
                className={`p-3 rounded-lg text-sm ${
                  msg.role === "user"
                    ? "bg-primary-100 text-primary-900 ml-8"
                    : "bg-gray-100 text-gray-800 mr-8"
                }`}
              >
                <p className="whitespace-pre-wrap">{msg.content}</p>
              </div>
            ))}
            {loading && (
              <div className="bg-gray-100 text-gray-500 p-3 rounded-lg text-sm mr-8 animate-pulse">
                Thinking...
              </div>
            )}
          </div>
          <div className="p-4 border-t">
            <div className="flex gap-2">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && sendMessage()}
                placeholder="Ask about procurement..."
                className="flex-1 border border-gray-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
              <button
                onClick={sendMessage}
                disabled={loading}
                className="px-4 py-2 bg-primary-600 text-white rounded text-sm hover:bg-primary-700 disabled:opacity-50 transition-colors"
              >
                Send
              </button>
            </div>
          </div>
        </aside>
      )}
    </div>
  );
}
