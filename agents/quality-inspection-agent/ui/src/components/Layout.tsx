import React from "react";
import { Link, useLocation } from "react-router-dom";

const NAV_ITEMS = [
  { path: "/", label: "Dashboard" },
  { path: "/defects", label: "Defect Logger" },
  { path: "/spc", label: "SPC Charts" },
  { path: "/capability", label: "Capability" },
  { path: "/capa", label: "CAPA Tracker" },
  { path: "/pareto", label: "Pareto" },
  { path: "/suppliers", label: "Suppliers" },
  { path: "/sampling", label: "Sampling" },
  { path: "/audit", label: "Audit Log" },
];

interface LayoutProps {
  children: React.ReactNode;
  onLogout: () => void;
  isLoggedIn: boolean;
}

export default function Layout({ children, onLogout, isLoggedIn }: LayoutProps) {
  const location = useLocation();

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="bg-quality-900 text-white shadow-lg">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-quality-500 rounded-lg flex items-center justify-center font-bold text-sm">QI</div>
            <h1 className="text-lg font-semibold">Quality Inspection AI Agent</h1>
          </div>
          <div className="flex items-center gap-4">
            <span className="text-sm text-quality-200">Manufacturing Quality Platform</span>
            {isLoggedIn && (
              <button onClick={onLogout} className="text-sm text-quality-200 hover:text-white transition">
                Logout
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Navigation */}
      <nav className="bg-white border-b shadow-sm">
        <div className="max-w-7xl mx-auto px-4">
          <div className="flex gap-1 overflow-x-auto">
            {NAV_ITEMS.map((item) => {
              const isActive = location.pathname === item.path || (item.path !== "/" && location.pathname.startsWith(item.path));
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`px-4 py-3 text-sm font-medium border-b-2 transition whitespace-nowrap ${
                    isActive
                      ? "border-quality-600 text-quality-700"
                      : "border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>
        </div>
      </nav>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6">{children}</main>

      {/* Footer */}
      <footer className="bg-gray-50 border-t py-4">
        <div className="max-w-7xl mx-auto px-4 text-center text-sm text-gray-500">
          Quality Inspection AI Agent v1.0.0 | Powered by AWS Bedrock Claude
        </div>
      </footer>
    </div>
  );
}
