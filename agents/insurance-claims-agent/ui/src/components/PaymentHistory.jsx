import React, { useState } from "react";
import { issuePayment } from "../utils/api";

const STATUS_COLORS = {
  pending: "#f39c12", approved: "#3498db", processing: "#9b59b6",
  issued: "#27ae60", cleared: "#2ecc71", voided: "#e74c3c", returned: "#e67e22",
};

const PAYMENT_TYPES = ["indemnity", "medical", "legal", "expense", "subrogation_recovery"];

export default function PaymentHistory({ claimId, payments, claim, onRefresh }) {
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ amount: "", payment_type: "indemnity", payee_name: "", payee_address: "", notes: "" });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  async function handleIssue(e) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await issuePayment(claimId, {
        ...form,
        amount: parseFloat(form.amount),
      });
      setShowForm(false);
      setForm({ amount: "", payment_type: "indemnity", payee_name: "", payee_address: "", notes: "" });
      onRefresh?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  const totalPaid = payments.reduce((s, p) => s + parseFloat(p.amount || 0), 0);

  return (
    <div>
      <div style={styles.header}>
        <h3 style={styles.title}>Payment History</h3>
        <div style={styles.headerRight}>
          <span style={styles.totalPaid}>
            Total Paid: ${totalPaid.toLocaleString("en-US", { minimumFractionDigits: 2 })}
          </span>
          {(claim.status === "approved" || claim.status === "settled") && (
            <button onClick={() => setShowForm(!showForm)} style={styles.issueBtn}>
              {showForm ? "Cancel" : "Issue Payment"}
            </button>
          )}
        </div>
      </div>

      {error && <div style={styles.error}>{error}</div>}

      {/* ── Issue Payment Form ────────────────────────────── */}
      {showForm && (
        <form onSubmit={handleIssue} style={styles.form}>
          <div style={styles.formGrid}>
            <div style={styles.field}>
              <label style={styles.label}>Amount ($)</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                value={form.amount}
                onChange={(e) => setForm({ ...form, amount: e.target.value })}
                style={styles.input}
                required
              />
            </div>
            <div style={styles.field}>
              <label style={styles.label}>Payment Type</label>
              <select
                value={form.payment_type}
                onChange={(e) => setForm({ ...form, payment_type: e.target.value })}
                style={styles.input}
              >
                {PAYMENT_TYPES.map((t) => (
                  <option key={t} value={t}>{t.replace(/_/g, " ")}</option>
                ))}
              </select>
            </div>
            <div style={styles.field}>
              <label style={styles.label}>Payee Name</label>
              <input
                type="text"
                value={form.payee_name}
                onChange={(e) => setForm({ ...form, payee_name: e.target.value })}
                style={styles.input}
                required
              />
            </div>
            <div style={styles.field}>
              <label style={styles.label}>Payee Address</label>
              <input
                type="text"
                value={form.payee_address}
                onChange={(e) => setForm({ ...form, payee_address: e.target.value })}
                style={styles.input}
              />
            </div>
          </div>
          <div style={styles.field}>
            <label style={styles.label}>Notes</label>
            <textarea
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
              style={{ ...styles.input, minHeight: 60, resize: "vertical" }}
            />
          </div>
          <button type="submit" disabled={submitting} style={styles.submitBtn}>
            {submitting ? "Processing..." : "Issue Payment"}
          </button>
        </form>
      )}

      {/* ── Payment Table ─────────────────────────────────── */}
      {payments.length > 0 ? (
        <table>
          <thead>
            <tr>
              <th>Reference</th>
              <th>Type</th>
              <th>Payee</th>
              <th>Amount</th>
              <th>Status</th>
              <th>Date</th>
            </tr>
          </thead>
          <tbody>
            {payments.map((p) => (
              <tr key={p.id}>
                <td style={{ fontFamily: "monospace", fontSize: 13 }}>{p.reference_number || "—"}</td>
                <td style={{ textTransform: "capitalize" }}>{p.payment_type.replace(/_/g, " ")}</td>
                <td>{p.payee_name}</td>
                <td style={{ fontWeight: 600 }}>${parseFloat(p.amount).toLocaleString("en-US", { minimumFractionDigits: 2 })}</td>
                <td>
                  <span style={{ ...styles.badge, background: STATUS_COLORS[p.payment_status] || "#95a5a6" }}>
                    {p.payment_status}
                  </span>
                </td>
                <td style={{ fontSize: 13 }}>{new Date(p.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p style={styles.empty}>No payments issued yet.</p>
      )}
    </div>
  );
}

const styles = {
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 },
  title: { fontSize: 16, fontWeight: 600 },
  headerRight: { display: "flex", gap: 16, alignItems: "center" },
  totalPaid: { fontSize: 16, fontWeight: 700, color: "#27ae60" },
  issueBtn: { padding: "8px 18px", background: "#3498db", color: "#fff", border: "none", borderRadius: 6, fontSize: 13, fontWeight: 600, cursor: "pointer" },
  error: { background: "#ffeaea", color: "#e74c3c", padding: 12, borderRadius: 6, marginBottom: 16, fontSize: 13 },
  form: { background: "#f8f9fa", padding: 20, borderRadius: 8, marginBottom: 20 },
  formGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12 },
  field: { marginBottom: 12 },
  label: { display: "block", fontSize: 12, fontWeight: 600, color: "#636e72", marginBottom: 4, textTransform: "uppercase", letterSpacing: 0.5 },
  input: { width: "100%", padding: "8px 12px", border: "1px solid #dfe6e9", borderRadius: 6, fontSize: 14, fontFamily: "inherit" },
  submitBtn: { padding: "10px 24px", background: "#27ae60", color: "#fff", border: "none", borderRadius: 6, fontSize: 14, fontWeight: 600, cursor: "pointer" },
  badge: { padding: "3px 10px", borderRadius: 12, color: "#fff", fontSize: 12, fontWeight: 600, textTransform: "capitalize" },
  empty: { color: "#636e72", textAlign: "center", padding: 40, fontSize: 14 },
};
