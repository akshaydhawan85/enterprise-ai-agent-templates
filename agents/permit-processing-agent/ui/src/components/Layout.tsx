import { Outlet, NavLink } from "react-router-dom";
import { Building2, ClipboardCheck, Map, Shield, Calendar, DollarSign, Clock, Search, FileText } from "lucide-react";

const navItems = [
  { to: "/applications", label: "Applications", icon: Building2 },
  { to: "/reviews", label: "Reviews", icon: ClipboardCheck },
  { to: "/zoning", label: "Zoning", icon: Map },
  { to: "/code-check", label: "Code Check", icon: Shield },
  { to: "/inspections", label: "Inspections", icon: Calendar },
  { to: "/fees", label: "Fees", icon: DollarSign },
  { to: "/timeline", label: "Timeline", icon: Clock },
  { to: "/status", label: "Status Lookup", icon: Search },
  { to: "/audit", label: "Audit Log", icon: FileText },
];

export default function Layout() {
  return (
    <div className="flex h-screen">
      <nav className="w-64 bg-gov-900 text-white flex flex-col">
        <div className="p-4 border-b border-gov-700">
          <h1 className="text-lg font-bold">Permit Portal</h1>
          <p className="text-xs text-gov-300 mt-1">AI-Powered Processing</p>
        </div>
        <ul className="flex-1 py-2 overflow-y-auto">
          {navItems.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-4 py-2.5 text-sm transition-colors ${
                    isActive
                      ? "bg-gov-700 text-white font-medium"
                      : "text-gov-200 hover:bg-gov-800 hover:text-white"
                  }`
                }
              >
                <Icon size={18} />
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
        <div className="p-4 border-t border-gov-700 text-xs text-gov-400">
          v1.0.0 &middot; Powered by AWS Bedrock
        </div>
      </nav>

      <main className="flex-1 overflow-y-auto bg-gray-50">
        <div className="p-6">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
