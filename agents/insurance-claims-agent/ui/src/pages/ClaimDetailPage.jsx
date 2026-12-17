import React, { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { getClaimDetail, triggerAssessment, getFraudAnalysis, getReserves, createSettlement, issuePayment, getAuditTrail } from "../utils/api";
import DocumentViewer from "../components/DocumentViewer";
import FraudAnalysis from "../components/FraudAnalysis";
import ReserveView from "../components/ReserveView";
import SettlementPanel from "../components/SettlementPanel";
import PaymentHistory from "../components/PaymentHistory";
import AuditTrail from "../components/AuditTrail";

const STATUS_COLORS = {
  fnol: "#3498db", under_investigation: "#e67e22", evaluation: "#9b59b6",
  negotiation: "#f39c12", approved: "#27ae60", denied: "#e74c3c",
  settled: "#2ecc71", closed: "#95a5a6", reopened: "#e74c3c",
  litigation: "#c0392b", subrogation: "#1abc9c",
};

export default function ClaimDetailPage() {
  const { id } = useParams();
  const [claim, setClaim] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [assessing, setAssessing] = useState(false);
  const [assessResult, setAssessResult] = useState(null);

  useEffect(() => { loadClaim(); }, [id]);

  async function loadClaim() {
    setLoading(true);
    try {
      const data = await getClaimDetail(id);
      setClaim(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleAssess() {
    setAssessing(true);
    try {
      const result = await triggerAssessment(id);
      setAssessResult(result);
      await loadClaim();
    } catch (err) {
      setError(err.message);
    } finally {
      setAssessing(false);
    }
  }

  if (loading) return <p style={{ padding: 40, textAlign: "center" }}>Loading claim...</p>;
  if (error) return <p style={{ padding: 40, textAlign: "center", color: "#e74c3c" }}>Error: {error}</p>;
  if (!claim) return <p style={{ padding: 40, textAlign: "center" }}>Claim not found</p>;

  const tabs = [
    { key: "overview", label: "Overview" },
    { key: "documents", label: `Documents (${claim.documents?.length || 0})` },
    { key: "fraud", label: "Fraud Analysis" },
    { key: "reserves", label: "Reserves" },
    { key: "settlement", label: "Settlement" },
    { key: "payments", label: `Payments (${claim.payments?.length || 0})` },
    { key: "audit", label: "Audit Trail" },
  ];

  return (
    <div>
      {/* ── Header ───────────────────────────────────────── */}
      <div style={styles.header}>
        <div>
          <Link to="/" style={{ color: "#636e72", fontSize: 13 }}>Dashboard</Link>
          <span style={{ color: "#636e72", margin: "0 8px" }}>/</span>
          <span style={{ fontSize: 13 }}>{claim.claim_number}</span>
          <h1 style={styles.title}>Claim {claim.claim_number}</h1>
        </div>
        <div style={styles.headerActions}>
          <span style={{ ...styles.badge, background: STATUS_COLORS[claim.status] || "#95a5a6" }}>
            {claim.status.replace(/_/g, " ")}
          </span>
          <button onClick={handleAssess} disabled={assessing} style={styles.assessBtn}>
            {assessing ? "Running AI Assessment..." : "Run AI Assessment"}
          </button>
        </div>
      </div>

      {/* ── Summary Cards ────────────────────────────────── */}
      <div style={styles.summaryGrid}>
        <SummaryCard label="Claim Type" value={claim.claim_type.replace(/_/g, " ")} />
        <SummaryCard label="Date of Loss" value={claim.date_of_loss} />
        <SummaryCard label="Claimant" value={claim.claimant_name} />
        <SummaryCard label="Fraud Risk" value={claim.fraud_risk} color={claim.fraud_risk === "high" || claim.fraud_risk === "critical" ? "#e74c3c" : "#27ae60"} />
        <SummaryCard label="Total Reserve" value={`$${parseFloat(claim.total_reserve || 0).toLocaleString()}`} />
        <SummaryCard label="Total Paid" value={`$${parseFloat(claim.total_paid || 0).toLocaleString()}`} />
      </div>

      {/* ── AI Assessment Result ──────────────────────────── */}
      {assessResult && (
        <div style={styles.assessResult}>
          <h3 style={{ marginBottom: 8 }}>AI Assessment Result ({assessResult.rounds} rounds, {assessResult.tool_calls.length} tool calls)</h3>
          <pre style={styles.assessPre}>{assessResult.response}</pre>
          {assessResult.tool_calls.length > 0 && (
            <details style={{ marginTop: 12 }}>
              <summary style={{ cursor: "pointer", fontSize: 13, color: "#636e72" }}>
                Tool calls ({assessResult.tool_calls.length})
              </summary>
              <ul style={{ marginTop: 8, paddingLeft: 20, fontSize: 13 }}>
                {assessResult.tool_calls.map((tc, i) => (
                  <li key={i} style={{ marginBottom: 4 }}>
                    <strong>{tc.tool_name}</strong> - {tc.status}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}

      {/* ── Tabs ─────────────────────────────────────────── */}
      <div style={styles.tabs}>
        {tabs.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            style={{ ...styles.tab, ...(activeTab === tab.key ? styles.tabActive : {}) }}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* ── Tab Content ──────────────────────────────────── */}
      <div style={styles.tabContent}>
        {activeTab === "overview" && <OverviewTab claim={claim} />}
        {activeTab === "documents" && <DocumentViewer claimId={id} documents={claim.documents || []} onRefresh={loadClaim} />}
        {activeTab === "fraud" && <FraudAnalysis claimId={id} indicators={claim.fraud_indicators || []} claim={claim} />}
        {activeTab === "reserves" && <ReserveView claimId={id} reserves={claim.reserves || []} claim={claim} />}
        {activeTab === "settlement" && <SettlementPanel claimId={id} claim={claim} onRefresh={loadClaim} />}
        {activeTab === "payments" && <PaymentHistory claimId={id} payments={claim.payments || []} claim={claim} onRefresh={loadClaim} />}
        {activeTab === "audit" && <AuditTrail claimId={id} timeline={claim.timeline || []} />}
      </div>
    </div>
  );
}

function OverviewTab({ claim }) {
  return (
    <div>
      <div style={styles.detailGrid}>
        <DetailRow label="Claim Number" value={claim.claim_number} />
        <DetailRow label="Policy ID" value={claim.policy_id} />
        <DetailRow label="Status" value={claim.status} />
        <DetailRow label="Date Reported" value={new Date(claim.date_reported).toLocaleString()} />
        <DetailRow label="Location" value={claim.location || "Not specified"} />
        <DetailRow label="Assigned Adjuster" value={claim.assigned_adjuster || "Unassigned"} />
        <DetailRow label="State" value={claim.state || "N/A"} />
        <DetailRow label="Authority Level" value={claim.authority_level} />
        <DetailRow label="Fraud Score" value={claim.fraud_score} />
      </div>
      <div style={{ marginTop: 20 }}>
        <h3 style={{ fontSize: 14, fontWeight: 600, color: "#636e72", marginBottom: 8 }}>Description</h3>
        <p style={{ fontSize: 14, lineHeight: 1.6, background: "#f8f9fa", padding: 16, borderRadius: 6 }}>
          {claim.description}
        </p>
      </div>
    </div>
  );
}

function DetailRow({ label, value }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ fontSize: 12, color: "#636e72", textTransform: "uppercase", letterSpacing: 0.5, marginBottom: 2 }}>{label}</div>
      <div style={{ fontSize: 14, fontWeight: 500 }}>{value || "—"}</div>
    </div>
  );
}

function SummaryCard({ label, value, color }) {
  return (
    <div style={styles.summaryCard}>
      <div style={{ fontSize: 11, color: "#636e72", textTransform: "uppercase", letterSpacing: 0.5 }}>{label}</div>
      <div style={{ fontSize: 18, fontWeight: 700, color: color || "#2d3436", marginTop: 4, textTransform: "capitalize" }}>{value}</div>
    </div>
  );
}

const styles = {
  header: { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 20 },
  title: { fontSize: 28, fontWeight: 700, marginTop: 4 },
  headerActions: { display: "flex", gap: 12, alignItems: "center" },
  badge: { padding: "4px 14px", borderRadius: 12, color: "#fff", fontSize: 13, fontWeight: 600, textTransform: "capitalize" },
  assessBtn: { padding: "10px 20px", background: "#1e3a5f", color: "#fff", border: "none", borderRadius: 6, fontSize: 14, fontWeight: 600 },
  summaryGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 12, marginBottom: 24 },
  summaryCard: { background: "#fff", padding: "14px 18px", borderRadius: 8, boxShadow: "0 1px 3px rgba(0,0,0,0.08)" },
  assessResult: { background: "#fff", padding: 20, borderRadius: 8, boxShadow: "0 1px 3px rgba(0,0,0,0.1)", marginBottom: 24, borderLeft: "4px solid #3498db" },
  assessPre: { background: "#f8f9fa", padding: 16, borderRadius: 6, fontSize: 13, lineHeight: 1.6, whiteSpace: "pre-wrap", maxHeight: 400, overflow: "auto" },
  tabs: { display: "flex", gap: 4, borderBottom: "2px solid #dfe6e9", marginBottom: 0 },
  tab: { padding: "10px 18px", border: "none", background: "transparent", fontSize: 14, color: "#636e72", cursor: "pointer", borderBottom: "2px solid transparent", marginBottom: -2, fontFamily: "inherit" },
  tabActive: { color: "#1e3a5f", fontWeight: 600, borderBottomColor: "#1e3a5f" },
  tabContent: { background: "#fff", padding: 24, borderRadius: "0 0 8px 8px", boxShadow: "0 1px 3px rgba(0,0,0,0.1)", minHeight: 300 },
  detailGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 4 },
};
