import { Link, Outlet, useParams } from "react-router-dom";
import { Scale, FileText, Search, Shield, BarChart3, Package, Network, ClipboardList } from "lucide-react";
import clsx from "clsx";

const NAV_ITEMS = [
  { label: "Matters", path: "/matters", icon: Scale, needsMatter: false },
  { label: "Documents", path: "documents", icon: FileText, needsMatter: true },
  { label: "Search", path: "documents", icon: Search, needsMatter: true },
  { label: "Review", path: "review", icon: ClipboardList, needsMatter: true },
  { label: "Privilege Log", path: "privilege-log", icon: Shield, needsMatter: true },
  { label: "TAR", path: "tar", icon: BarChart3, needsMatter: true },
  { label: "Productions", path: "productions", icon: Package, needsMatter: true },
  { label: "Entities", path: "entities", icon: Network, needsMatter: true },
  { label: "Audit", path: "audit", icon: ClipboardList, needsMatter: true },
];

export default function Layout() {
  const { matterId } = useParams();

  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <nav className="w-56 bg-navy-900 text-white flex flex-col">
        <div className="p-4 border-b border-navy-700">
          <h1 className="text-lg font-bold">eDiscovery Agent</h1>
          <p className="text-xs text-gray-400 mt-1">AI-Powered Review</p>
        </div>
        <ul className="flex-1 p-2 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            if (item.needsMatter && !matterId) return null;
            const to = item.needsMatter ? `/matters/${matterId}/${item.path}` : item.path;
            const Icon = item.icon;
            return (
              <li key={item.label}>
                <Link
                  to={to}
                  className={clsx(
                    "flex items-center gap-2 px-3 py-2 rounded text-sm hover:bg-navy-700 transition-colors"
                  )}
                >
                  <Icon size={16} />
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>
        <div className="p-3 border-t border-navy-700 text-xs text-gray-400">
          v1.0.0
        </div>
      </nav>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto p-6">
        <Outlet />
      </main>
    </div>
  );
}
