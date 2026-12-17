import React, { useState } from "react";
import { getReserves } from "../utils/api";

const METHOD_LABELS = {
  severity_based_benchmark: "Severity-Based Benchmark",
  factor_based: "Factor-Based (IBNR)",
  loss_development_factor: "Loss Development Factor",
};

export default function ReserveView({ claimId, reserves: initialReserves, claim }) {
  const [reserves, setReserves] = useState(initialReserves || []);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [estimateData, setEstimateData] = useState(null);

  async function runEstimation() {
    setLoading(true);
    setError(null);
    try {
      const data = await getReserves(claimId);
      setReserves(data.reserves || []);
      setEstimateData(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const totalReserve = reserves.reduce((s, r) => s + parseFloat(r.amount || 0), 0);
  const totalCase = reserves.reduce((s, r) => s + parseFloat(r.case_reserve || 0), 0);
  const totalIBNR = reserves.reduce((s, r) => s + parseFloat(r.ibnr_reserve || 0), 0);

  return (
    <div>
      <div style={styles.header}>
        <h3 style={styles.title}>Reserve Estimates</h3>
        <button onClick={runEstimation} disabled={loading} style={styles.btn}>
          {loading ? "Estimating..." : reserves.length > 0 ? "Re-estimate Reserves" : "Estimate Reserves"}
        </button>
      </div>

      {error && <div style={styles.error}>{error}</div>}

      {/* ── Summary ───────────────────────────────────────── */}
      <div style={styles.summaryGrid}>
        <div style={styles.summaryCard}>
          <div style={styles.summaryLabel}>Total Reserve</div>
          <div style={styles.summaryValue}>${totalReserve.toLocaleString("en-US", { minimumFractionDigits: 2 })}</div>
        </div>
        <div style={styles.summaryCard}>
          <div style={styles.summaryLabel}>Case Reserve</div>
          <div style={styles.summaryValue}>${totalCase.toLocaleString("en-US", { minimumFractionDigits: 2 })}</div>
        </div>
        <div style={styles.summaryCard}>
          <div style={styles.summaryLabel}>IBNR</div>
          <div style={styles.summaryValue}>${totalIBNR.toLocaleString("en-US", { minimumFractionDigits: 2 })}</div>
        </div>
        {estimateData?.adequacy_rating && (
          <div style={styles.summaryCard}>
            <div style={styles.summaryLabel}>Adequacy</div>
            <div style={{ ...styles.summaryValue, textTransform: "capitalize", color: estimateData.adequacy_rating === "adequate" ? "#27ae60" : "#f39c12" }}>
              {estimateData.adequacy_rating.replace(/_/g, " ")}
            </div>
          </div>
        )}
      </div>

      {/* ── Reserve Breakdown ─────────────────────────────── */}
      {reserves.length > 0 ? (
        <div>
          <h4 style={styles.sectionTitle}>Reserve Components</h4>
          <table>
            <thead>
              <tr>
                <th>Type</th>
                <th>Amount</th>
                <th>Methodology</th>
                <th>LDF</th>
                <th>Confidence</th>
                <th>Notes</th>
              </tr>
            </thead>
            <tbody>
              {reserves.map((r) => (
                <tr key={r.id}>
                  <td style={{ textTransform: "capitalize", fontWeight: 600 }}>{r.reserve_type.replace(/_/g, " ")}</td>
                  <td>${parseFloat(r.amount).toLocaleString("en-US", { minimumFractionDigits: 2 })}</td>
                  <td style={{ fontSize: 13 }}>{METHOD_LABELS[r.methodology] || r.methodology}</td>
                  <td>{parseFloat(r.loss_development).toFixed(4)}</td>
                  <td>{(parseFloat(r.confidence_level) * 100).toFixed(0)}%</td>
                  <td style={{ fontSize: 12, color: "#636e72", maxWidth: 300 }}>{r.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {/* ── Visual Bar Chart ─────────────────────────── */}
          <div style={styles.chartSection}>
            <h4 style={styles.sectionTitle}>Reserve Composition</h4>
            {reserves.map((r) => {
              const pct = totalReserve > 0 ? (parseFloat(r.amount) / totalReserve) * 100 : 0;
              const colors = { case_reserve: "#3498db", ibnr: "#e67e22", loss_development: "#9b59b6" };
              return (
                <div key={r.id} style={styles.barRow}>
                  <div style={styles.barLabel}>{r.reserve_type.replace(/_/g, " ")}</div>
                  <div style={styles.barTrack}>
                    <div style={{ ...styles.barFill, width: `${pct}%`, background: colors[r.reserve_type] || "#3498db" }} />
                  </div>
                  <div style={styles.barPct}>{pct.toFixed(1)}%</div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <p style={styles.empty}>No reserves established. Click "Estimate Reserves" to calculate.</p>
      )}

      {estimateData?.notes && (
        <div style={styles.notes}>
          <strong>Notes:</strong> {estimateData.notes}
        </div>
      )}
    </div>
  );
}

const styles = {
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 },
  title: { fontSize: 16, fontWeight: 600 },
  btn: { padding: "8px 18px", background: "#27ae60", color: "#fff", border: "none", borderRadius: 6, fontSize: 13, fontWeight: 600, cursor: "pointer" },
  error: { background: "#ffeaea", color: "#e74c3c", padding: 12, borderRadius: 6, marginBottom: 16, fontSize: 13 },
  summaryGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 12, marginBottom: 24 },
  summaryCard: { background: "#f8f9fa", padding: "14px 18px", borderRadius: 6 },
  summaryLabel: { fontSize: 11, color: "#636e72", textTransform: "uppercase", letterSpacing: 0.5 },
  summaryValue: { fontSize: 20, fontWeight: 700, marginTop: 4 },
  sectionTitle: { fontSize: 14, fontWeight: 600, color: "#636e72", marginBottom: 12, marginTop: 24 },
  chartSection: { marginTop: 8 },
  barRow: { display: "flex", alignItems: "center", gap: 12, marginBottom: 10 },
  barLabel: { width: 140, fontSize: 13, textTransform: "capitalize", fontWeight: 500 },
  barTrack: { flex: 1, height: 20, background: "#eee", borderRadius: 4, overflow: "hidden" },
  barFill: { height: "100%", borderRadius: 4, transition: "width 0.5s ease" },
  barPct: { width: 50, fontSize: 13, fontWeight: 600, textAlign: "right" },
  empty: { color: "#636e72", textAlign: "center", padding: 40, fontSize: 14 },
  notes: { marginTop: 20, padding: 16, background: "#f8f9fa", borderRadius: 6, fontSize: 13, lineHeight: 1.6 },
};
