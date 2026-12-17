import { Link, Outlet, useLocation } from "react-router-dom";
import clsx from "clsx";

const NAV_ITEMS = [
  { to: "/programs", label: "Programs" },
  { to: "/compliance", label: "Compliance" },
  { to: "/conflicts", label: "Conflicts" },
  { to: "/audit", label: "Audit Log" },
];

export default function Layout() {
  const { pathname } = useLocation();

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-brand-900 text-white shadow-md">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <Link to="/" className="text-xl font-bold tracking-tight">
            Grant Review Agent
          </Link>
          <nav className="flex gap-1">
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className={clsx(
                  "px-3 py-1.5 rounded-md text-sm font-medium transition-colors",
                  pathname.startsWith(item.to)
                    ? "bg-white/20 text-white"
                    : "text-white/70 hover:text-white hover:bg-white/10"
                )}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
      </header>
      <main className="flex-1 max-w-7xl mx-auto w-full px-4 py-6">
        <Outlet />
      </main>
      <footer className="bg-gray-100 border-t text-center text-xs text-gray-500 py-3">
        Grant Review AI Agent v1.0.0 &mdash; Powered by AWS Bedrock Claude
      </footer>
    </div>
  );
}
