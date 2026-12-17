import React, { useState } from "react";
import { uploadDocument } from "../utils/api";

const DOC_TYPES = [
  "accident_report", "police_report", "medical_record", "medical_bill",
  "repair_estimate", "photo", "witness_statement", "policy_document",
  "correspondence", "legal_document", "expert_report", "other",
];

const TYPE_ICONS = {
  accident_report: "[ AR ]", police_report: "[ PR ]", medical_record: "[ MR ]",
  medical_bill: "[ MB ]", repair_estimate: "[ RE ]", photo: "[ PH ]",
  witness_statement: "[ WS ]", policy_document: "[ PD ]", correspondence: "[ CO ]",
  legal_document: "[ LD ]", expert_report: "[ ER ]", other: "[ OT ]",
};

export default function DocumentViewer({ claimId, documents, onRefresh }) {
  const [uploading, setUploading] = useState(false);
  const [docType, setDocType] = useState("accident_report");
  const [error, setError] = useState(null);
  const [expanded, setExpanded] = useState(null);

  async function handleUpload(e) {
    const file = e.target.files[0];
    if (!file) return;

    setUploading(true);
    setError(null);

    const formData = new FormData();
    formData.append("file", file);
    formData.append("document_type", docType);
    formData.append("uploaded_by", "adjuster");

    try {
      await uploadDocument(claimId, formData);
      onRefresh?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <div>
      <div style={styles.header}>
        <h3 style={styles.title}>Claim Documents</h3>
        <div style={styles.uploadBar}>
          <select value={docType} onChange={(e) => setDocType(e.target.value)} style={styles.select}>
            {DOC_TYPES.map((t) => (
              <option key={t} value={t}>{t.replace(/_/g, " ")}</option>
            ))}
          </select>
          <label style={styles.uploadBtn}>
            {uploading ? "Uploading..." : "Upload Document"}
            <input type="file" hidden onChange={handleUpload} disabled={uploading} />
          </label>
        </div>
      </div>

      {error && <div style={styles.error}>{error}</div>}

      {documents.length === 0 ? (
        <p style={styles.empty}>No documents uploaded yet. Upload claim documents above.</p>
      ) : (
        <div style={styles.docList}>
          {documents.map((doc) => (
            <div key={doc.id} style={styles.docCard}>
              <div style={styles.docHeader} onClick={() => setExpanded(expanded === doc.id ? null : doc.id)}>
                <span style={styles.docIcon}>{TYPE_ICONS[doc.document_type] || "[ ? ]"}</span>
                <div style={styles.docInfo}>
                  <div style={styles.docName}>{doc.file_name}</div>
                  <div style={styles.docMeta}>
                    {doc.document_type.replace(/_/g, " ")} | {doc.file_size ? `${(doc.file_size / 1024).toFixed(1)} KB` : "N/A"} | {new Date(doc.created_at).toLocaleString()}
                  </div>
                </div>
                {doc.classification?.confidence && (
                  <span style={styles.confidence}>
                    {Math.round(doc.classification.confidence * 100)}% match
                  </span>
                )}
              </div>

              {expanded === doc.id && (
                <div style={styles.docExpanded}>
                  {doc.classification?.detected_type && (
                    <div style={styles.detectedType}>
                      AI Classification: <strong>{doc.classification.detected_type.replace(/_/g, " ")}</strong>
                    </div>
                  )}
                  {doc.extracted_text && (
                    <div style={styles.extractedSection}>
                      <h4 style={styles.extractedTitle}>Extracted Text</h4>
                      <pre style={styles.extractedText}>{doc.extracted_text.substring(0, 1000)}{doc.extracted_text.length > 1000 ? "..." : ""}</pre>
                    </div>
                  )}
                  {doc.extracted_data && Object.keys(doc.extracted_data).length > 0 && (
                    <div style={styles.extractedSection}>
                      <h4 style={styles.extractedTitle}>Extracted Fields</h4>
                      <div style={styles.fieldsGrid}>
                        {Object.entries(doc.extracted_data).map(([key, val]) => (
                          <div key={key} style={styles.fieldItem}>
                            <span style={styles.fieldKey}>{key.replace(/_/g, " ")}:</span>
                            <span style={styles.fieldVal}>{Array.isArray(val) ? val.join(", ") : String(val)}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

const styles = {
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 },
  title: { fontSize: 16, fontWeight: 600 },
  uploadBar: { display: "flex", gap: 8, alignItems: "center" },
  select: { padding: "6px 10px", border: "1px solid #dfe6e9", borderRadius: 6, fontSize: 13 },
  uploadBtn: { padding: "8px 16px", background: "#1e3a5f", color: "#fff", borderRadius: 6, fontSize: 13, fontWeight: 600, cursor: "pointer" },
  error: { background: "#ffeaea", color: "#e74c3c", padding: 12, borderRadius: 6, marginBottom: 16, fontSize: 13 },
  empty: { color: "#636e72", fontSize: 14, textAlign: "center", padding: 40 },
  docList: { display: "flex", flexDirection: "column", gap: 8 },
  docCard: { border: "1px solid #dfe6e9", borderRadius: 8, overflow: "hidden" },
  docHeader: { display: "flex", alignItems: "center", padding: "12px 16px", cursor: "pointer", gap: 12 },
  docIcon: { fontFamily: "monospace", fontSize: 13, color: "#636e72", background: "#f8f9fa", padding: "4px 8px", borderRadius: 4 },
  docInfo: { flex: 1 },
  docName: { fontSize: 14, fontWeight: 600 },
  docMeta: { fontSize: 12, color: "#636e72", marginTop: 2, textTransform: "capitalize" },
  confidence: { fontSize: 12, color: "#27ae60", fontWeight: 600 },
  docExpanded: { padding: "0 16px 16px", borderTop: "1px solid #f1f2f6" },
  detectedType: { fontSize: 13, marginTop: 12, padding: "8px 12px", background: "#e8f4f8", borderRadius: 4, textTransform: "capitalize" },
  extractedSection: { marginTop: 12 },
  extractedTitle: { fontSize: 13, fontWeight: 600, color: "#636e72", marginBottom: 6 },
  extractedText: { background: "#f8f9fa", padding: 12, borderRadius: 4, fontSize: 12, lineHeight: 1.5, whiteSpace: "pre-wrap", maxHeight: 200, overflow: "auto" },
  fieldsGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(250px, 1fr))", gap: 8 },
  fieldItem: { fontSize: 13, padding: "6px 10px", background: "#f8f9fa", borderRadius: 4 },
  fieldKey: { fontWeight: 600, textTransform: "capitalize", marginRight: 6 },
  fieldVal: { color: "#2d3436" },
};
