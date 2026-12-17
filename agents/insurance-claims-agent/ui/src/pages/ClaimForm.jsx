import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { createClaim } from "../utils/api";

const CLAIM_TYPES = [
  "auto_collision", "auto_comprehensive", "auto_liability",
  "property_damage", "bodily_injury", "personal_injury_protection",
  "uninsured_motorist", "homeowners", "renters",
  "commercial_property", "workers_compensation", "general_liability",
];

export default function ClaimForm() {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    policy_number: "",
    claim_type: "auto_collision",
    date_of_loss: "",
    location: "",
    description: "",
    claimant_name: "",
    claimant_phone: "",
    claimant_email: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  function update(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const result = await createClaim(form);
      navigate(`/claims/${result.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div style={styles.container}>
      <h1 style={styles.title}>File New Claim (FNOL)</h1>
      <p style={styles.subtitle}>First Notice of Loss — initial claim intake and documentation</p>

      {error && <div style={styles.error}>{error}</div>}

      <form onSubmit={handleSubmit} style={styles.form}>
        {/* Policy & Claim Type */}
        <div style={styles.row}>
          <Field label="Policy Number" required>
            <input
              type="text"
              value={form.policy_number}
              onChange={(e) => update("policy_number", e.target.value)}
              placeholder="e.g., POL-2024-001234"
              style={styles.input}
              required
            />
          </Field>
          <Field label="Claim Type" required>
            <select
              value={form.claim_type}
              onChange={(e) => update("claim_type", e.target.value)}
              style={styles.input}
            >
              {CLAIM_TYPES.map((t) => (
                <option key={t} value={t}>{t.replace(/_/g, " ")}</option>
              ))}
            </select>
          </Field>
        </div>

        {/* Date & Location */}
        <div style={styles.row}>
          <Field label="Date of Loss" required>
            <input
              type="date"
              value={form.date_of_loss}
              onChange={(e) => update("date_of_loss", e.target.value)}
              style={styles.input}
              required
            />
          </Field>
          <Field label="Location">
            <input
              type="text"
              value={form.location}
              onChange={(e) => update("location", e.target.value)}
              placeholder="Address or description of loss location"
              style={styles.input}
            />
          </Field>
        </div>

        {/* Claimant Info */}
        <div style={styles.row}>
          <Field label="Claimant Name" required>
            <input
              type="text"
              value={form.claimant_name}
              onChange={(e) => update("claimant_name", e.target.value)}
              placeholder="Full name"
              style={styles.input}
              required
            />
          </Field>
          <Field label="Claimant Phone">
            <input
              type="tel"
              value={form.claimant_phone}
              onChange={(e) => update("claimant_phone", e.target.value)}
              placeholder="555-555-5555"
              style={styles.input}
            />
          </Field>
          <Field label="Claimant Email">
            <input
              type="email"
              value={form.claimant_email}
              onChange={(e) => update("claimant_email", e.target.value)}
              placeholder="email@example.com"
              style={styles.input}
            />
          </Field>
        </div>

        {/* Description */}
        <Field label="Description of Loss" required>
          <textarea
            value={form.description}
            onChange={(e) => update("description", e.target.value)}
            placeholder="Describe what happened in detail: circumstances, damages, injuries, other parties involved..."
            style={{ ...styles.input, minHeight: 120, resize: "vertical" }}
            required
            minLength={10}
          />
        </Field>

        {/* Submit */}
        <div style={styles.actions}>
          <button type="button" onClick={() => navigate("/")} style={styles.cancelBtn}>
            Cancel
          </button>
          <button type="submit" disabled={submitting} style={styles.submitBtn}>
            {submitting ? "Filing Claim..." : "File Claim"}
          </button>
        </div>
      </form>
    </div>
  );
}

function Field({ label, required, children }) {
  return (
    <div style={styles.field}>
      <label style={styles.label}>
        {label} {required && <span style={{ color: "#e74c3c" }}>*</span>}
      </label>
      {children}
    </div>
  );
}

const styles = {
  container: { maxWidth: 900, margin: "0 auto" },
  title: { fontSize: 28, fontWeight: 700, marginBottom: 4 },
  subtitle: { color: "#636e72", fontSize: 14, marginBottom: 24 },
  form: { background: "#fff", borderRadius: 8, padding: 32, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" },
  row: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 16, marginBottom: 16 },
  field: { display: "flex", flexDirection: "column", marginBottom: 8 },
  label: { fontSize: 13, fontWeight: 600, color: "#636e72", marginBottom: 6, textTransform: "uppercase", letterSpacing: 0.5 },
  input: { padding: "10px 14px", border: "1px solid #dfe6e9", borderRadius: 6, fontSize: 14, width: "100%", fontFamily: "inherit" },
  actions: { display: "flex", justifyContent: "flex-end", gap: 12, marginTop: 24, paddingTop: 16, borderTop: "1px solid #dfe6e9" },
  cancelBtn: { padding: "10px 24px", border: "1px solid #dfe6e9", borderRadius: 6, background: "#fff", fontSize: 14, fontWeight: 600 },
  submitBtn: { padding: "10px 24px", border: "none", borderRadius: 6, background: "#1e3a5f", color: "#fff", fontSize: 14, fontWeight: 600 },
  error: { background: "#ffeaea", color: "#e74c3c", padding: "12px 16px", borderRadius: 6, marginBottom: 16, fontSize: 14 },
};
