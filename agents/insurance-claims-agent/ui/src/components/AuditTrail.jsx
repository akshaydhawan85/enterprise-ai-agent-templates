import React, { useState } from "react";
import { getAuditTrail } from "../utils/api";

const ACTION_COLORS = {
  claim_created: "#3498db",
  claim_updated: "#2980b9",
  claim_status_changed: "#e67e22",
  claim_assigned: "#9b59b6",
  document_uploaded: "#1abc9c",
  document_parsed: "#16a085",
  ai_assessment_run: "#8e44ad",
  fraud_analysis_run: "#e74c3c",
  fraud_alert_created: "#c0392b",
  reserve_created: "#27ae60",
  settlement_created: "#f39c12",
  settlement_approved: "#27ae60",
  approval_granted: "#2ecc71",
  approval_denied: "#e74c3c",
  payment_created: "#3498db",
  payment_approved: "#27ae60",
  payment_issued: "#2ecc71",
};

export default function AuditTrail({ claimId, timeline: initialTimeline }) {
  const [timeline, setTimeline] = useState(initialTimeline || []);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function refresh() {
    setLoading(true);
    try {
      const data = await getAuditTrail("claim", claimId);
      setTimeline(data.entries || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div style={styles.header}>
        <h3 style={styles.title}>Audit Trail</h3>
        <button onClick={refresh} disabled={loading} style={styles.refreshBtn}>
          {loading ? "Loading..." : "Refresh"}
        </button>
      </div>

      {error && <div style={styles.error}>{error}</div>}

      {timeline.length === 0 ? (
        <p style={styles.empty}>No audit entries yet.</p>
      ) : (
        <div style={styles.timeline}>
          {timeline.map((entry, i) => {
            const color = ACTION_COLORS[entry.action] || "#95a5a6";
            return (
              <div key={entry.id || i} style={styles.entry}>
                <div style={styles.entryLine}>
                  <div style={{ ...styles.dot, background: color }} />
                  {i < timeline.length - 1 && <div style={styles.connector} />}
                </div>
                <div style={styles.entryContent}>
                  <div style={styles.entryHeader}>
                    <span style={{ ...styles.actionBadge, background: color }}>
                      {entry.action.replace(/_/g, " ")}
                    </span>
                    <span style={styles.entryTime}>
                      {entry.created_at ? new Date(entry.created_at).toLocaleString() : ""}
                    </span>
                  </div>
                  <div style={styles.entryActor}>
                    By: <strong>{entry.actor}</strong>
                    {entry.ip_address && <span style={styles.ip}> ({entry.ip_address})</span>}
                  </div>
                  {entry.notes && (
                    <div style={styles.entryNotes}>{entry.notes}</div>
                  )}
                  {entry.new_values && Object.keys(entry.new_values).length > 0 && (
                    <details style={styles.details}>
                      <summary style={styles.detailsSummary}>Changes</summary>
                      <div style={styles.changesList}>
                        {entry.old_values && Object.keys(entry.old_values).length > 0 && (
                          <div>
                            <span style={styles.changeLabel}>From:</span>
                            <pre style={styles.changePre}>{JSON.stringify(entry.old_values, null, 2)}</pre>
                          </div>
                        )}
                        <div>
                          <span style={styles.changeLabel}>To:</span>
                          <pre style={styles.changePre}>{JSON.stringify(entry.new_values, null, 2)}</pre>
                        </div>
                      </div>
                    </details>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

const styles = {
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 },
  title: { fontSize: 16, fontWeight: 600 },
  refreshBtn: { padding: "6px 16px", background: "#fff", border: "1px solid #dfe6e9", borderRadius: 6, fontSize: 13, cursor: "pointer" },
  error: { background: "#ffeaea", color: "#e74c3c", padding: 12, borderRadius: 6, marginBottom: 16, fontSize: 13 },
  empty: { color: "#636e72", textAlign: "center", padding: 40, fontSize: 14 },
  timeline: { display: "flex", flexDirection: "column" },
  entry: { display: "flex", gap: 16, minHeight: 60 },
  entryLine: { display: "flex", flexDirection: "column", alignItems: "center", width: 20 },
  dot: { width: 12, height: 12, borderRadius: "50%", flexShrink: 0 },
  connector: { width: 2, flex: 1, background: "#dfe6e9", marginTop: 4 },
  entryContent: { flex: 1, paddingBottom: 20 },
  entryHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 },
  actionBadge: { padding: "2px 10px", borderRadius: 10, color: "#fff", fontSize: 11, fontWeight: 600, textTransform: "capitalize" },
  entryTime: { fontSize: 12, color: "#636e72" },
  entryActor: { fontSize: 13, color: "#2d3436", marginTop: 4 },
  ip: { fontSize: 12, color: "#95a5a6" },
  entryNotes: { fontSize: 13, color: "#636e72", marginTop: 4, fontStyle: "italic" },
  details: { marginTop: 8 },
  detailsSummary: { fontSize: 12, color: "#636e72", cursor: "pointer" },
  changesList: { marginTop: 4 },
  changeLabel: { fontSize: 11, fontWeight: 600, color: "#636e72" },
  changePre: { fontSize: 11, background: "#f8f9fa", padding: 8, borderRadius: 4, marginTop: 2, marginBottom: 8 },
};
