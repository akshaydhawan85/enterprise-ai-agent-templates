import React, { useCallback, useState } from "react";
import { uploadContract, triggerAnalysis } from "../api";
import type { ContractType } from "../types";

interface Props {
  onUploaded: (id: string) => void;
}

const CONTRACT_TYPES: { value: ContractType; label: string }[] = [
  { value: "nda", label: "NDA" },
  { value: "msa", label: "MSA" },
  { value: "saas", label: "SaaS Agreement" },
  { value: "employment", label: "Employment" },
  { value: "procurement", label: "Procurement" },
  { value: "sow", label: "SOW" },
  { value: "other", label: "Other" },
];

export function ContractUpload({ onUploaded }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [contractType, setContractType] = useState<ContractType>("other");
  const [position, setPosition] = useState("buyer");
  const [counterparty, setCounterparty] = useState("");
  const [uploading, setUploading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const dropped = e.dataTransfer.files[0];
    if (dropped) setFile(dropped);
  }, []);

  const handleSubmit = async () => {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const result = await uploadContract(file, contractType, position, counterparty || undefined);
      await triggerAnalysis(result.id);
      onUploaded(result.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <h2 className="text-2xl font-bold">Upload Contract</h2>

      <div
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        className={`border-2 border-dashed rounded-lg p-12 text-center transition ${
          dragOver ? "border-blue-500 bg-blue-50" : "border-gray-300"
        }`}
      >
        {file ? (
          <p className="text-sm font-medium">{file.name} ({(file.size / 1024).toFixed(0)} KB)</p>
        ) : (
          <div>
            <p className="text-gray-500 mb-2">Drag and drop a contract file here</p>
            <p className="text-xs text-gray-400">PDF, DOCX, or TXT up to 50 MB</p>
          </div>
        )}
        <input
          type="file"
          accept=".pdf,.docx,.doc,.txt"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="mt-4"
        />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium mb-1">Contract Type</label>
          <select
            value={contractType}
            onChange={(e) => setContractType(e.target.value as ContractType)}
            className="w-full border rounded px-3 py-2 text-sm"
          >
            {CONTRACT_TYPES.map((t) => (
              <option key={t.value} value={t.value}>{t.label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">Company Position</label>
          <select
            value={position}
            onChange={(e) => setPosition(e.target.value)}
            className="w-full border rounded px-3 py-2 text-sm"
          >
            <option value="buyer">Buyer</option>
            <option value="seller">Seller</option>
          </select>
        </div>
      </div>

      <div>
        <label className="block text-sm font-medium mb-1">Counterparty (optional)</label>
        <input
          type="text"
          value={counterparty}
          onChange={(e) => setCounterparty(e.target.value)}
          placeholder="e.g., Acme Corporation"
          className="w-full border rounded px-3 py-2 text-sm"
        />
      </div>

      {error && <p className="text-red-600 text-sm">{error}</p>}

      <button
        onClick={handleSubmit}
        disabled={!file || uploading}
        className="w-full bg-blue-600 text-white py-2 rounded font-medium hover:bg-blue-700 disabled:opacity-50"
      >
        {uploading ? "Uploading & Analyzing..." : "Upload & Analyze"}
      </button>
    </div>
  );
}
