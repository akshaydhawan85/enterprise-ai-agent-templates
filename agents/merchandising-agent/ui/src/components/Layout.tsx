import React from "react";
import { clsx } from "clsx";

interface NavItem {
  key: string;
  label: string;
  icon: string;
}

const NAV_ITEMS: NavItem[] = [
  { key: "dashboard", label: "Dashboard", icon: "BarChart3" },
  { key: "assortment", label: "Assortment", icon: "LayoutGrid" },
  { key: "pricing", label: "Pricing", icon: "DollarSign" },
  { key: "markdown", label: "Markdowns", icon: "TrendingDown" },
  { key: "planogram", label: "Planogram", icon: "Columns" },
  { key: "trends", label: "Trends", icon: "Radar" },
  { key: "basket", label: "Basket", icon: "ShoppingCart" },
  { key: "audit", label: "Audit", icon: "Shield" },
];

interface LayoutProps {
  children: React.ReactNode;
  activePage: string;
  onNavigate: (page: string) => void;
}

export default function Layout({ children, activePage, onNavigate }: LayoutProps) {
  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-900 text-white flex flex-col flex-shrink-0">
        <div className="px-6 py-5 border-b border-slate-700">
          <h1 className="text-lg font-bold tracking-tight">Merchandising AI</h1>
          <p className="text-xs text-slate-400 mt-1">Enterprise Agent Platform</p>
        </div>

        <nav className="flex-1 py-4 overflow-y-auto">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => onNavigate(item.key)}
              className={clsx(
                "w-full flex items-center gap-3 px-6 py-2.5 text-sm transition-colors",
                activePage === item.key
                  ? "bg-merch-600 text-white font-medium"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              )}
            >
              <span className="w-5 h-5 flex items-center justify-center text-xs font-mono opacity-60">
                {item.icon.slice(0, 2)}
              </span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className="px-6 py-4 border-t border-slate-700">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-merch-500 flex items-center justify-center text-sm font-bold">
              M
            </div>
            <div>
              <p className="text-sm font-medium">Merch Director</p>
              <p className="text-xs text-slate-400">merch_director</p>
            </div>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto">
        <div className="p-6">{children}</div>
      </main>
    </div>
  );
}
