import React, { useState } from "react";
import { chatWithAgent } from "../api";
import type { AgentResponse } from "../types";
import clsx from "clsx";

interface LayoutProps {
  children: React.ReactNode;
  currentView: string;
  onNavigate: (view: string) => void;
}

const NAV_ITEMS = [
  { key: "dashboard", label: "Grid Dashboard" },
  { key: "forecast", label: "Load Forecast" },
  { key: "generation", label: "Generation Mix" },
  { key: "dispatch", label: "Dispatch Schedule" },
  { key: "renewable", label: "Renewable Monitor" },
  { key: "demand-response", label: "Demand Response" },
  { key: "congestion", label: "Congestion Map" },
  { key: "audit", label: "Audit Log" },
];

export default function Layout({ children, currentView, onNavigate }: LayoutProps) {
  const [chatOpen, setChatOpen] = useState(false);
  const [chatInput, setChatInput] = useState("");
  const [chatHistory, setChatHistory] = useState<Array<{ role: string; text: string }>>([]);
  const [loading, setLoading] = useState(false);

  const sendMessage = async () => {
    if (!chatInput.trim() || loading) return;
    const msg = chatInput.trim();
    setChatInput("");
    setChatHistory((h) => [...h, { role: "user", text: msg }]);
    setLoading(true);
    try {
      const resp: AgentResponse = await chatWithAgent(msg);
      setChatHistory((h) => [...h, { role: "assistant", text: resp.response }]);
    } catch (e) {
      setChatHistory((h) => [...h, { role: "assistant", text: `Error: ${e}` }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <nav className="w-64 bg-gray-900 border-r border-gray-800 flex flex-col">
        <div className="p-4 border-b border-gray-800">
          <h1 className="text-lg font-bold text-green-400">GridOpt AI</h1>
          <p className="text-xs text-gray-500 mt-1">Grid Optimization Agent</p>
        </div>
        <ul className="flex-1 overflow-y-auto py-2">
          {NAV_ITEMS.map((item) => (
            <li key={item.key}>
              <button
                onClick={() => onNavigate(item.key)}
                className={clsx(
                  "w-full text-left px-4 py-2.5 text-sm transition-colors",
                  currentView === item.key
                    ? "bg-green-900/30 text-green-400 border-r-2 border-green-400"
                    : "text-gray-400 hover:bg-gray-800 hover:text-gray-200",
                )}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
        <div className="p-4 border-t border-gray-800">
          <button
            onClick={() => setChatOpen(!chatOpen)}
            className="w-full px-4 py-2 bg-green-700 hover:bg-green-600 text-white rounded text-sm font-medium"
          >
            {chatOpen ? "Close AI Chat" : "Open AI Chat"}
          </button>
        </div>
      </nav>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto p-6">{children}</main>

      {/* Chat panel */}
      {chatOpen && (
        <aside className="w-96 bg-gray-900 border-l border-gray-800 flex flex-col">
          <div className="p-4 border-b border-gray-800">
            <h2 className="font-semibold text-green-400">GridOpt AI Assistant</h2>
          </div>
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {chatHistory.map((msg, i) => (
              <div
                key={i}
                className={clsx(
                  "p-3 rounded-lg text-sm",
                  msg.role === "user"
                    ? "bg-green-900/30 ml-8"
                    : "bg-gray-800 mr-8",
                )}
              >
                <p className="text-xs text-gray-500 mb-1">
                  {msg.role === "user" ? "You" : "GridOpt AI"}
                </p>
                <p className="whitespace-pre-wrap">{msg.text}</p>
              </div>
            ))}
            {loading && (
              <div className="bg-gray-800 p-3 rounded-lg mr-8 text-sm text-gray-400">
                Analyzing grid conditions...
              </div>
            )}
          </div>
          <div className="p-4 border-t border-gray-800 flex gap-2">
            <input
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendMessage()}
              placeholder="Ask about grid operations..."
              className="flex-1 bg-gray-800 border border-gray-700 rounded px-3 py-2 text-sm focus:outline-none focus:border-green-500"
            />
            <button
              onClick={sendMessage}
              disabled={loading}
              className="px-4 py-2 bg-green-700 hover:bg-green-600 rounded text-sm font-medium disabled:opacity-50"
            >
              Send
            </button>
          </div>
        </aside>
      )}
    </div>
  );
}
