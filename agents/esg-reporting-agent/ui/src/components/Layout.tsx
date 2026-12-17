import { NavLink, Outlet } from "react-router-dom";
import clsx from "clsx";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard" },
  { to: "/emissions", label: "Emissions" },
  { to: "/materiality", label: "Materiality" },
  { to: "/frameworks", label: "Frameworks" },
  { to: "/targets", label: "Targets" },
  { to: "/reports", label: "Reports" },
  { to: "/benchmark", label: "Benchmark" },
  { to: "/data", label: "Data Collection" },
  { to: "/audit", label: "Audit Log" },
];

export default function Layout() {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-900 text-white flex flex-col">
        <div className="p-6 border-b border-gray-800">
          <h1 className="text-xl font-bold tracking-tight">ESG Agent</h1>
          <p className="text-sm text-gray-400 mt-1">Sustainability Reporting</p>
        </div>
        <nav className="flex-1 overflow-y-auto py-4">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                clsx(
                  "block px-6 py-3 text-sm transition-colors",
                  isActive
                    ? "bg-emerald-600/20 text-emerald-400 border-r-2 border-emerald-400"
                    : "text-gray-300 hover:bg-gray-800 hover:text-white"
                )
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t border-gray-800 text-xs text-gray-500">
          v1.0.0 &middot; Powered by AWS Bedrock
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto bg-gray-50 p-8">
        <Outlet />
      </main>
    </div>
  );
}
