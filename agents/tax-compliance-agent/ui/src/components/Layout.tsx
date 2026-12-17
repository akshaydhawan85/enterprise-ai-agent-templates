import type { ReactNode } from "react";
import type { PageId } from "../types";
import {
  LayoutDashboard,
  Search,
  FileText,
  Globe,
  Calendar,
  Shield,
  Scale,
  Link2,
} from "lucide-react";

interface Props {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
  children: ReactNode;
}

const NAV_ITEMS: { id: PageId; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "research", label: "Tax Research", icon: Search },
  { id: "positions", label: "Positions", icon: FileText },
  { id: "transfer-pricing", label: "Transfer Pricing", icon: Scale },
  { id: "treaties", label: "Treaty Network", icon: Globe },
  { id: "calendar", label: "Filing Calendar", icon: Calendar },
  { id: "approvals", label: "Approvals", icon: Shield },
  { id: "evidence", label: "Evidence Chain", icon: Link2 },
];

export default function Layout({ currentPage, onNavigate, children }: Props) {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* ---- Sidebar ---- */}
      <aside className="flex w-64 flex-col bg-sidebar text-gray-200">
        {/* Brand */}
        <div className="flex h-16 items-center gap-2 border-b border-gray-700 px-5">
          <Scale className="h-6 w-6 text-indigo-400" />
          <div className="leading-tight">
            <span className="block text-sm font-bold text-white">
              Tax Compliance
            </span>
            <span className="block text-[10px] uppercase tracking-widest text-gray-400">
              Filing Agent
            </span>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = currentPage === id;
            return (
              <button
                key={id}
                onClick={() => onNavigate(id)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors ${
                  active
                    ? "bg-sidebar-active text-white font-medium"
                    : "text-gray-300 hover:bg-sidebar-hover hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 flex-shrink-0" />
                {label}
              </button>
            );
          })}
        </nav>

        {/* Footer */}
        <div className="border-t border-gray-700 px-5 py-3 text-[10px] text-gray-500">
          v1.0.0 &middot; AI-Powered
        </div>
      </aside>

      {/* ---- Main content ---- */}
      <main className="flex-1 overflow-y-auto bg-surface">
        <div className="mx-auto max-w-7xl px-6 py-6">{children}</div>
      </main>
    </div>
  );
}
