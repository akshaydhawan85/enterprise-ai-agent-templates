import { Link, Outlet, useLocation } from "react-router-dom";

const NAV_ITEMS = [
  { path: "/wells", label: "Wells" },
  { path: "/audit", label: "Audit Log" },
];

export default function Layout() {
  const location = useLocation();

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="bg-petroleum-800 text-white shadow-lg">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-3">
            <div className="w-9 h-9 bg-petroleum-400 rounded-lg flex items-center justify-center font-bold text-lg">
              W
            </div>
            <div>
              <h1 className="text-lg font-semibold leading-tight">Well Planning Agent</h1>
              <p className="text-xs text-petroleum-300">AI-Powered Drilling Optimization</p>
            </div>
          </Link>
          <nav className="flex gap-1">
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.path}
                to={item.path}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                  location.pathname.startsWith(item.path)
                    ? "bg-petroleum-600 text-white"
                    : "text-petroleum-200 hover:bg-petroleum-700"
                }`}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="bg-gray-100 border-t border-gray-200 py-3 text-center text-xs text-gray-500">
        Well Planning AI Agent v1.0.0 | Powered by AWS Bedrock Claude
      </footer>
    </div>
  );
}
