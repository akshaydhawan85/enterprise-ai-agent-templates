import React, { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { listClaims, getHealth } from "../utils/api";

const STATUS_COLORS = {
  fnol: "#3498db",
  under_investigation: "#e67e22",
  evaluation: "#9b59b6",
  negotiation: "#f39c12",
  approved: "#27ae60",
  denied: "#e74c3c",
  settled: "#2ecc71",
  closed: "#95a5a6",
  reopened: "#e74c3c",
  litigation: "#c0392b",
  subrogation: "#1abc9c",
};

const FRAUD_COLORS = {
  low: "#27ae60",
  medium: "#f39c12",
  high: "#e67e22",
  critical: "#e74c3c",
};

export default function Dashboard() {
  const [claims, setClaims] = useState([]);
  const [health, setHealth] = useState(null);
  const [stats, setStats] = useState({});
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState({ status: "", page: 1 });

  useEffect(() => {
    loadData();
  }, [filter]);

  async function loadData() {
    setLoading(true);
    try {
      const params = { page: filter.page, page_size: 20 };
      if (filter.status) params.status = filter.status;
      const [claimData, healthData] = await Promise.all([
        listClaims(params),
        getHealth().catch(() => null),
      ]);
      setClaims(claimData.claims || []);
      setHealth(healthData);
      computeStats(claimData.claims || []);
    } catch (err) {
      console.error("Dashboard load error:", err);
    } finally {
      setLoading(false);
    }
  }

  function computeStats(claims) {
    const totalReserve = claims.reduce((s, c) => s + parseFloat(c.total_reserve || 0), 0);
    const totalPaid = claims.reduce((s, c) => s + parseFloat(c.total_paid || 0), 0);
    const fraudAlerts = claims.filter((c) => c.fraud_risk === "high" || c.fraud_risk === "critical").length;
    const statusCounts = {};
    claims.forEach((c) => { statusCounts[c.status] = (statusCounts[c.status] || 0) + 1; });
    setStats({ totalReserve, totalPaid, fraudAlerts, statusCounts, total: claims.length });
  }

  return (
    <div>
      <h1 style={styles.title}>Claims Dashboard</h1>

      {/* ── Summary Cards ───────────────────────────────── */}
      <div style={styles.cards}>
        <Card label="Active Claims" value={stats.total || 0} color="#3498db" />
        <Card label="Total Reserves" value={`$${(stats.totalReserve || 0).toLocaleString("en-US", { minimumFractionDigits: 2 })}`} color="#27ae60" />
        <Card label="Total Paid" value={`$${(stats.totalPaid || 0).toLocaleString("en-US", { minimumFractionDigits: 2 })}`} color="#9b59b6" />
        <Card label="Fraud Alerts" value={stats.fraudAlerts || 0} color={stats.fraudAlerts > 0 ? "#e74c3c" : "#27ae60"} />
      </div>

      {/* ── Pipeline ────────────────────────────────────── */}
      {stats.statusCounts && Object.keys(stats.statusCounts).length > 0 && (
        <div style={styles.section}>
          <h2 style={styles.sectionTitle}>Claims Pipeline</h2>
          <div style={styles.pipeline}>
            {Object.entries(stats.statusCounts).map(([status, count]) => (
              <div
                key={status}
                style={{ ...styles.pipelineItem, borderLeftColor: STATUS_COLORS[status] || "#95a5a6" }}
                onClick={() => setFilter({ ...filter, status: status === filter.status ? "" : status })}
              >
                <div style={styles.pipelineCount}>{count}</div>
                <div style={styles.pipelineLabel}>{status.replace(/_/g, " ")}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Filter Bar ──────────────────────────────────── */}
      <div style={styles.filterBar}>
        <select
          value={filter.status}
          onChange={(e) => setFilter({ ...filter, status: e.target.value, page: 1 })}
          style={styles.select}
        >
          <option value="">All Statuses</option>
          {Object.keys(STATUS_COLORS).map((s) => (
            <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
          ))}
        </select>
        <Link to="/claims/new" style={styles.newBtn}>+ File New Claim</Link>
      </div>

      {/* ── Claims Table ────────────────────────────────── */}
      {loading ? (
        <p style={{ padding: 24, textAlign: "center", color: "#636e72" }}>Loading claims...</p>
      ) : claims.length === 0 ? (
        <p style={{ padding: 24, textAlign: "center", color: "#636e72" }}>No claims found. File a new claim to get started.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Claim #</th>
              <th>Type</th>
              <th>Status</th>
              <th>Claimant</th>
              <th>Date of Loss</th>
              <th>Fraud Risk</th>
              <th>Reserve</th>
              <th>Paid</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((c) => (
              <tr key={c.id}>
                <td>
                  <Link to={`/claims/${c.id}`} style={{ color: "#2980b9", fontWeight: 600 }}>
                    {c.claim_number}
                  </Link>
                </td>
                <td>{c.claim_type.replace(/_/g, " ")}</td>
                <td>
                  <span style={{ ...styles.badge, background: STATUS_COLORS[c.status] || "#95a5a6" }}>
                    {c.status.replace(/_/g, " ")}
                  </span>
                </td>
                <td>{c.claimant_name}</td>
                <td>{c.date_of_loss}</td>
                <td>
                  <span style={{ ...styles.badge, background: FRAUD_COLORS[c.fraud_risk] || "#27ae60" }}>
                    {c.fraud_risk}
                  </span>
                </td>
                <td>${parseFloat(c.total_reserve || 0).toLocaleString()}</td>
                <td>${parseFloat(c.total_paid || 0).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {/* ── System Health ───────────────────────────────── */}
      {health && (
        <div style={{ ...styles.section, marginTop: 32 }}>
          <h2 style={styles.sectionTitle}>System Health</h2>
          <div style={styles.healthGrid}>
            <div>Status: <strong>{health.status}</strong></div>
            <div>Database: <strong>{health.database}</strong></div>
            <div>Version: <strong>{health.version}</strong></div>
            <div>Uptime: <strong>{Math.round(health.uptime_seconds)}s</strong></div>
          </div>
        </div>
      )}
    </div>
  );
}

function Card({ label, value, color }) {
  return (
    <div style={{ ...styles.card, borderTopColor: color }}>
      <div style={{ color, fontSize: 28, fontWeight: 700 }}>{value}</div>
      <div style={{ color: "#636e72", fontSize: 13, marginTop: 4 }}>{label}</div>
    </div>
  );
}

const styles = {
  title: { fontSize: 28, fontWeight: 700, marginBottom: 24 },
  cards: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 16, marginBottom: 24 },
  card: { background: "#fff", borderRadius: 8, padding: "20px 24px", boxShadow: "0 1px 3px rgba(0,0,0,0.1)", borderTop: "3px solid" },
  section: { background: "#fff", borderRadius: 8, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)", marginBottom: 24 },
  sectionTitle: { fontSize: 16, fontWeight: 600, marginBottom: 16, color: "#2d3436" },
  pipeline: { display: "flex", gap: 12, flexWrap: "wrap" },
  pipelineItem: { padding: "12px 16px", background: "#f8f9fa", borderRadius: 6, borderLeft: "4px solid", cursor: "pointer", minWidth: 120, transition: "all .15s" },
  pipelineCount: { fontSize: 24, fontWeight: 700 },
  pipelineLabel: { fontSize: 12, color: "#636e72", textTransform: "capitalize", marginTop: 2 },
  filterBar: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 },
  select: { padding: "8px 12px", borderRadius: 6, border: "1px solid #dfe6e9", fontSize: 14 },
  newBtn: { padding: "8px 20px", background: "#27ae60", color: "#fff", borderRadius: 6, fontSize: 14, fontWeight: 600 },
  badge: { padding: "3px 10px", borderRadius: 12, color: "#fff", fontSize: 12, fontWeight: 600, textTransform: "capitalize", whiteSpace: "nowrap" },
  healthGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 12, fontSize: 14 },
};
