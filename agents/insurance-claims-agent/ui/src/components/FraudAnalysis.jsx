import React, { useState, useEffect } from "react";
import { getFraudAnalysis } from "../utils/api";

const RISK_COLORS = { low: "#27ae60", medium: "#f39c12", high: "#e67e22", critical: "#e74c3c" };

export default function FraudAnalysis({ claimId, indicators: initialIndicators, claim }) {
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function runAnalysis() {
    setLoading(true);
    setError(null);
    try {
      const data = await getFraudAnalysis(claimId);
      setAnalysis(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (initialIndicators.length > 0) {
      setAnalysis({
        overall_score: claim.fraud_score,
        risk_level: claim.fraud_risk,
        indicators: initialIndicators,
      });
    }
  }, [initialIndicators]);

  const indicators = analysis?.indicators || [];
  const overallScore = parseFloat(analysis?.overall_score || claim.fraud_score || 0);
  const riskLevel = analysis?.risk_level || claim.fraud_risk || "low";

  return (
    <div>
      <div style={styles.header}>
        <h3 style={styles.title}>Fraud Analysis</h3>
        <button onClick={runAnalysis} disabled={loading} style={styles.runBtn}>
          {loading ? "Analyzing..." : indicators.length > 0 ? "Re-run Analysis" : "Run Fraud Analysis"}
        </button>
      </div>

      {error && <div style={styles.error}>{error}</div>}

      {/* ── Overall Score ─────────────────────────────────── */}
      <div style={styles.scoreSection}>
        <div style={styles.scoreBig}>
          <div style={{ ...styles.scoreCircle, borderColor: RISK_COLORS[riskLevel] }}>
            <span style={{ fontSize: 32, fontWeight: 700, color: RISK_COLORS[riskLevel] }}>
              {(overallScore * 100).toFixed(0)}
            </span>
            <span style={{ fontSize: 12, color: "#636e72" }}>/ 100</span>
          </div>
          <div style={{ marginTop: 8 }}>
            <span style={{ ...styles.badge, background: RISK_COLORS[riskLevel] }}>
              {riskLevel} risk
            </span>
          </div>
        </div>
        {analysis?.recommendation && (
          <div style={styles.recommendation}>
            <strong>Recommendation:</strong> {analysis.recommendation}
          </div>
        )}
        {analysis?.auto_refer && (
          <div style={styles.autoRefer}>
            AUTO-REFER TO SIU: Fraud score exceeds automatic referral threshold
          </div>
        )}
      </div>

      {/* ── 10 Indicators Visualization ───────────────────── */}
      {indicators.length > 0 && (
        <div style={styles.indicatorsSection}>
          <h4 style={styles.sectionTitle}>Fraud Indicators (10 Red Flags)</h4>
          <div style={styles.indicatorsList}>
            {indicators.map((ind, i) => {
              const score = parseFloat(ind.score || 0);
              const severity = ind.severity || "low";
              const flagged = ind.flagged;

              return (
                <div key={ind.id || i} style={{ ...styles.indicator, borderLeftColor: RISK_COLORS[severity] }}>
                  <div style={styles.indHeader}>
                    <div style={styles.indName}>
                      {flagged && <span style={styles.flagIcon}>[!]</span>}
                      {ind.indicator_name}
                    </div>
                    <div style={styles.indScore}>
                      <span style={{ color: RISK_COLORS[severity], fontWeight: 700 }}>
                        {(score * 100).toFixed(0)}%
                      </span>
                    </div>
                  </div>
                  <div style={styles.indBar}>
                    <div style={{ ...styles.indBarFill, width: `${score * 100}%`, background: RISK_COLORS[severity] }} />
                  </div>
                  <div style={styles.indCode}>{ind.indicator_code} | {ind.description}</div>
                  {ind.evidence && Object.keys(ind.evidence).length > 0 && (
                    <details style={styles.evidenceDetails}>
                      <summary style={styles.evidenceSummary}>Evidence</summary>
                      <pre style={styles.evidencePre}>{JSON.stringify(ind.evidence, null, 2)}</pre>
                    </details>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {indicators.length === 0 && !loading && (
        <p style={styles.empty}>
          No fraud analysis has been run yet. Click "Run Fraud Analysis" to evaluate this claim.
        </p>
      )}
    </div>
  );
}

const styles = {
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 },
  title: { fontSize: 16, fontWeight: 600 },
  runBtn: { padding: "8px 18px", background: "#e74c3c", color: "#fff", border: "none", borderRadius: 6, fontSize: 13, fontWeight: 600, cursor: "pointer" },
  error: { background: "#ffeaea", color: "#e74c3c", padding: 12, borderRadius: 6, marginBottom: 16, fontSize: 13 },
  scoreSection: { background: "#f8f9fa", padding: 24, borderRadius: 8, marginBottom: 24, textAlign: "center" },
  scoreBig: { display: "flex", flexDirection: "column", alignItems: "center" },
  scoreCircle: { width: 100, height: 100, borderRadius: "50%", border: "4px solid", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", background: "#fff" },
  badge: { padding: "4px 14px", borderRadius: 12, color: "#fff", fontSize: 13, fontWeight: 600, textTransform: "capitalize" },
  recommendation: { marginTop: 16, fontSize: 14, lineHeight: 1.6, textAlign: "left", padding: "12px 16px", background: "#fff", borderRadius: 6 },
  autoRefer: { marginTop: 12, padding: "12px 16px", background: "#ffeaea", color: "#e74c3c", borderRadius: 6, fontWeight: 700, fontSize: 14 },
  indicatorsSection: { marginTop: 8 },
  sectionTitle: { fontSize: 14, fontWeight: 600, color: "#636e72", marginBottom: 12 },
  indicatorsList: { display: "flex", flexDirection: "column", gap: 10 },
  indicator: { padding: "12px 16px", border: "1px solid #dfe6e9", borderRadius: 6, borderLeft: "4px solid" },
  indHeader: { display: "flex", justifyContent: "space-between", alignItems: "center" },
  indName: { fontSize: 14, fontWeight: 600 },
  indScore: { fontSize: 14 },
  flagIcon: { color: "#e74c3c", marginRight: 6, fontWeight: 700 },
  indBar: { height: 6, background: "#eee", borderRadius: 3, marginTop: 8, overflow: "hidden" },
  indBarFill: { height: "100%", borderRadius: 3, transition: "width 0.5s ease" },
  indCode: { fontSize: 12, color: "#636e72", marginTop: 6 },
  evidenceDetails: { marginTop: 8 },
  evidenceSummary: { fontSize: 12, color: "#636e72", cursor: "pointer" },
  evidencePre: { fontSize: 11, background: "#f8f9fa", padding: 8, borderRadius: 4, marginTop: 4, maxHeight: 150, overflow: "auto" },
  empty: { color: "#636e72", textAlign: "center", padding: 40, fontSize: 14 },
};
