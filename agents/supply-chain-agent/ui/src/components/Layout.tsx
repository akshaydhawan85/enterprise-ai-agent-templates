import {
  BarChart3,
  AlertTriangle,
  Globe,
  Package,
  Truck,
  Factory,
  Activity,
  Settings,
} from "lucide-react";
import type { View } from "../types";

interface LayoutProps {
  currentView: View;
  onNavigate: (view: View) => void;
  children: React.ReactNode;
}

interface NavItem {
  id: View;
  label: string;
  icon: React.ReactNode;
}

const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Dashboard", icon: <BarChart3 size={20} /> },
  { id: "disruption", label: "Disruptions", icon: <AlertTriangle size={20} /> },
  { id: "analysis", label: "Analysis", icon: <Activity size={20} /> },
  { id: "simulation", label: "Simulation", icon: <Globe size={20} /> },
  { id: "suppliers", label: "Suppliers", icon: <Factory size={20} /> },
  { id: "inventory", label: "Inventory", icon: <Package size={20} /> },
  { id: "shipments", label: "Shipments", icon: <Truck size={20} /> },
];

export default function Layout({ currentView, onNavigate, children }: LayoutProps) {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* ---- Sidebar ---- */}
      <aside className="flex w-64 flex-col bg-sidebar text-white">
        {/* Brand */}
        <div className="flex h-16 items-center gap-3 border-b border-white/10 px-5">
          <Globe size={28} className="text-blue-400" />
          <div className="leading-tight">
            <p className="text-sm font-bold tracking-wide">Control Tower</p>
            <p className="text-[10px] uppercase tracking-widest text-gray-400">
              Supply Chain
            </p>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map((item) => {
            const active = currentView === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onNavigate(item.id)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-sidebar-active text-white"
                    : "text-gray-300 hover:bg-sidebar-hover hover:text-white"
                }`}
              >
                {item.icon}
                {item.label}
              </button>
            );
          })}
        </nav>

        {/* Footer */}
        <div className="border-t border-white/10 p-4">
          <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-gray-400 transition-colors hover:bg-sidebar-hover hover:text-white">
            <Settings size={18} />
            Settings
          </button>
          <p className="mt-3 px-3 text-[10px] text-gray-500">v1.0.0</p>
        </div>
      </aside>

      {/* ---- Main content ---- */}
      <main className="flex-1 overflow-y-auto bg-gray-50 p-6">{children}</main>
    </div>
  );
}
