import React, { useState } from "react";
import { createSettlement, approveClaim } from "../utils/api";

const AUTHORITY_LEVELS = ["auto", "adjuster", "supervisor", "manager", "director"];

export default function SettlementPanel({ claimId, claim, onRefresh }) {
  const [creating, setCreating] = useState(false);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState(null);
  const [notes, setNotes] = useState("");
  const [approver, setApprover] = useState("");
  const [authLevel, setAuthLevel] = useState("supervisor");
  const [settlement, setSettlement] = useState(null);

  async function handleCreateSettlement() {
    setCreating(true);
    setError(null);
    try {
      const result = await createSettlement(claimId, { notes });
      setSettlement(result);
      onRefresh?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function handleApprove() {
    if (!approver.trim()) {
      setError("Approver name is required");
      return;
    }
    setApproving(true);
    setError(null);
    try {
      await approveClaim(claimId, {
        approved_by: approver,
        authority_level: authLevel,
        notes: `Settlement approval by ${approver}`,
      });
      onRefresh?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setApproving(false);
    }
  }

  return (
    <div>
      <h3 style={styles.title}>Settlement</h3>
      {error && <div style={styles.error}>{error}</div>}

      {/* ── Create Settlement ─────────────────────────────── */}
      <div style={styles.section}>
        <h4 style={styles.sectionTitle}>Generate Settlement Offer</h4>
        <div style={styles.field}>
          <label style={styles.label}>Notes</label>
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Optional notes for the settlement offer..."
            style={styles.textarea}
          />
        </div>
        <button onClick={handleCreateSettlement} disabled={creating} style={styles.createBtn}>
          {creating ? "Generating..." : "Generate Settlement Offer"}
        </button>
      </div>

      {/* ── Settlement Details ────────────────────────────── */}
      {settlement && (
        <div style={styles.section}>
          <h4 style={styles.sectionTitle}>Settlement Offer</h4>
          <div style={styles.offerGrid}>
            <div style={styles.offerCard}>
              <div style={styles.offerLabel}>Offer Amount</div>
              <div style={styles.offerAmount}>${parseFloat(settlement.offer_amount).toLocaleString("en-US", { minimumFractionDigits: 2 })}</div>
            </div>
            <div style={styles.offerCard}>
              <div style={styles.offerLabel}>Authority Required</div>
              <div style={{ ...styles.offerAmount, fontSize: 18, textTransform: "capitalize" }}>{settlement.authority_required}</div>
            </div>
            <div style={styles.offerCard}>
              <div style={styles.offerLabel}>Status</div>
              <div style={{ ...styles.offerAmount, fontSize: 18, color: settlement.approved ? "#27ae60" : "#f39c12" }}>
                {settlement.approved ? "Approved" : "Pending Approval"}
              </div>
            </div>
          </div>

          {settlement.itemized_breakdown && Object.keys(settlement.itemized_breakdown).length > 0 && (
            <div style={styles.breakdown}>
              <h5 style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>Itemized Breakdown</h5>
              <table>
                <tbody>
                  {Object.entries(settlement.itemized_breakdown)
                    .filter(([k, v]) => typeof v === "string" && !isNaN(parseFloat(v)) && k !== "claim_id")
                    .map(([key, val]) => (
                      <tr key={key}>
                        <td style={{ textTransform: "capitalize", fontSize: 13 }}>{key.replace(/_/g, " ")}</td>
                        <td style={{ textAlign: "right", fontWeight: 600, fontSize: 13 }}>
                          {key.includes("pct") || key.includes("factor") ? val : `$${parseFloat(val).toLocaleString()}`}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ── Approval Section ──────────────────────────────── */}
      {(settlement || claim.status === "negotiation" || claim.status === "evaluation") && (
        <div style={styles.section}>
          <h4 style={styles.sectionTitle}>Authority Approval</h4>
          <div style={styles.approvalGrid}>
            <div style={styles.field}>
              <label style={styles.label}>Approver Name</label>
              <input
                type="text"
                value={approver}
                onChange={(e) => setApprover(e.target.value)}
                placeholder="Full name of approver"
                style={styles.input}
              />
            </div>
            <div style={styles.field}>
              <label style={styles.label}>Authority Level</label>
              <select value={authLevel} onChange={(e) => setAuthLevel(e.target.value)} style={styles.input}>
                {AUTHORITY_LEVELS.map((l) => (
                  <option key={l} value={l}>{l}</option>
                ))}
              </select>
            </div>
          </div>
          <div style={styles.authorityInfo}>
            <strong>Authority Limits:</strong> Auto (under $10K) | Supervisor ($10K-$50K) | Manager ($50K-$250K) | Director (over $250K)
          </div>
          <button onClick={handleApprove} disabled={approving} style={styles.approveBtn}>
            {approving ? "Approving..." : "Approve Settlement"}
          </button>
        </div>
      )}
    </div>
  );
}

const styles = {
  title: { fontSize: 16, fontWeight: 600, marginBottom: 20 },
  error: { background: "#ffeaea", color: "#e74c3c", padding: 12, borderRadius: 6, marginBottom: 16, fontSize: 13 },
  section: { background: "#f8f9fa", padding: 20, borderRadius: 8, marginBottom: 16 },
  sectionTitle: { fontSize: 14, fontWeight: 600, color: "#636e72", marginBottom: 12 },
  field: { marginBottom: 12 },
  label: { display: "block", fontSize: 12, fontWeight: 600, color: "#636e72", marginBottom: 4, textTransform: "uppercase", letterSpacing: 0.5 },
  input: { width: "100%", padding: "8px 12px", border: "1px solid #dfe6e9", borderRadius: 6, fontSize: 14, fontFamily: "inherit" },
  textarea: { width: "100%", padding: "8px 12px", border: "1px solid #dfe6e9", borderRadius: 6, fontSize: 14, fontFamily: "inherit", minHeight: 80, resize: "vertical" },
  createBtn: { padding: "10px 24px", background: "#9b59b6", color: "#fff", border: "none", borderRadius: 6, fontSize: 14, fontWeight: 600, cursor: "pointer" },
  offerGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 12, marginBottom: 16 },
  offerCard: { background: "#fff", padding: "14px 18px", borderRadius: 6 },
  offerLabel: { fontSize: 11, color: "#636e72", textTransform: "uppercase", letterSpacing: 0.5 },
  offerAmount: { fontSize: 22, fontWeight: 700, marginTop: 4 },
  breakdown: { marginTop: 16 },
  approvalGrid: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginBottom: 12 },
  authorityInfo: { fontSize: 12, color: "#636e72", marginBottom: 16, padding: "8px 12px", background: "#fff", borderRadius: 4 },
  approveBtn: { padding: "10px 24px", background: "#27ae60", color: "#fff", border: "none", borderRadius: 6, fontSize: 14, fontWeight: 600, cursor: "pointer" },
};
