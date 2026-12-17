import React from "react";
import { Routes, Route, Link, useLocation } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import ClaimForm from "./pages/ClaimForm";
import ClaimDetailPage from "./pages/ClaimDetailPage";

const NAV_ITEMS = [
  { path: "/", label: "Dashboard" },
  { path: "/claims/new", label: "File Claim (FNOL)" },
];

export default function App() {
  const { pathname } = useLocation();

  return (
    <div style={styles.app}>
      <style>{globalCSS}</style>
      {/* ── Header ──────────────────────────────────────── */}
      <header style={styles.header}>
        <div style={styles.headerInner}>
          <Link to="/" style={styles.logo}>
            Insurance Claims Agent
          </Link>
          <nav style={styles.nav}>
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.path}
                to={item.path}
                style={{
                  ...styles.navLink,
                  ...(pathname === item.path ? styles.navLinkActive : {}),
                }}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
      </header>

      {/* ── Main Content ────────────────────────────────── */}
      <main style={styles.main}>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/claims/new" element={<ClaimForm />} />
          <Route path="/claims/:id" element={<ClaimDetailPage />} />
        </Routes>
      </main>

      {/* ── Footer ──────────────────────────────────────── */}
      <footer style={styles.footer}>
        <span>Insurance Claims Agent v1.0.0</span>
        <span>Enterprise AI Claims Processing</span>
      </footer>
    </div>
  );
}

const globalCSS = `
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f5f6fa; color: #2d3436; }
  a { text-decoration: none; color: inherit; }
  button { cursor: pointer; }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 10px 14px; text-align: left; border-bottom: 1px solid #dfe6e9; }
  th { background: #f8f9fa; font-weight: 600; font-size: 0.85rem; color: #636e72; text-transform: uppercase; letter-spacing: 0.5px; }
  tr:hover { background: #f1f2f6; }
`;

const styles = {
  app: { minHeight: "100vh", display: "flex", flexDirection: "column" },
  header: { background: "#1e3a5f", color: "#fff", padding: "0 24px", position: "sticky", top: 0, zIndex: 100, boxShadow: "0 2px 8px rgba(0,0,0,0.15)" },
  headerInner: { maxWidth: 1400, margin: "0 auto", display: "flex", alignItems: "center", justifyContent: "space-between", height: 56 },
  logo: { fontSize: 18, fontWeight: 700, color: "#fff", letterSpacing: -0.5 },
  nav: { display: "flex", gap: 4 },
  navLink: { padding: "6px 16px", borderRadius: 6, fontSize: 14, color: "rgba(255,255,255,0.8)", transition: "all .15s" },
  navLinkActive: { background: "rgba(255,255,255,0.15)", color: "#fff" },
  main: { flex: 1, maxWidth: 1400, margin: "0 auto", padding: "24px 24px 48px", width: "100%" },
  footer: { background: "#1e3a5f", color: "rgba(255,255,255,0.6)", padding: "12px 24px", display: "flex", justifyContent: "space-between", fontSize: 12 },
};
