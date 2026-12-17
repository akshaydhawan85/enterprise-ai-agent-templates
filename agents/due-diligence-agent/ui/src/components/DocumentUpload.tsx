import React, { useState, useCallback, useRef, useEffect } from "react";
import { FileText, Upload, X, CheckCircle, AlertCircle, Loader2 } from "lucide-react";
import { uploadDocument, listDocuments } from "../api/client";
import { DocStatusBadge } from "./StatusBadge";
import type { DocumentRecord } from "../types";

const DEAL_ROOM_ID = localStorage.getItem("deal_room_id") ?? "demo";
const ACCEPTED_TYPES = [
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "application/msword",
];

export default function DocumentUpload() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const fetchDocuments = useCallback(async () => {
    try {
      const docs = await listDocuments(DEAL_ROOM_ID);
      setDocuments(docs);
    } catch {
      /* best-effort */
    }
  }, []);

  useEffect(() => {
    fetchDocuments();
    const interval = setInterval(fetchDocuments, 10_000);
    return () => clearInterval(interval);
  }, [fetchDocuments]);

  const handleFiles = async (files: FileList | File[]) => {
    const fileArray = Array.from(files).filter(
      (f) => ACCEPTED_TYPES.includes(f.type) || /\.(pdf|docx|doc)$/i.test(f.name),
    );
    if (fileArray.length === 0) {
      setError("Only PDF and DOCX files are accepted.");
      return;
    }

    setUploading(true);
    setError(null);
    setUploadProgress(0);

    for (let i = 0; i < fileArray.length; i++) {
      try {
        await uploadDocument(DEAL_ROOM_ID, fileArray[i]);
        setUploadProgress(Math.round(((i + 1) / fileArray.length) * 100));
      } catch (err) {
        setError(`Failed to upload ${fileArray[i].name}: ${err instanceof Error ? err.message : String(err)}`);
      }
    }

    setUploading(false);
    await fetchDocuments();
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files);
  };

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-gray-900">Document Upload</h2>

      {/* Drag-drop zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={onDrop}
        onClick={() => fileRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed p-12 transition-colors ${
          dragActive ? "drop-zone-active border-legal-600" : "border-gray-300 hover:border-gray-400"
        }`}
      >
        <Upload className="mb-3 h-10 w-10 text-gray-400" />
        <p className="text-sm font-medium text-gray-700">
          Drag &amp; drop PDF or DOCX files here, or click to browse
        </p>
        <p className="mt-1 text-xs text-gray-400">
          Supports PDF, DOCX. Multiple files allowed.
        </p>
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.docx,.doc"
          multiple
          className="hidden"
          onChange={(e) => e.target.files && handleFiles(e.target.files)}
        />
      </div>

      {/* Upload progress */}
      {uploading && (
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-sm text-blue-700">
            <Loader2 className="h-4 w-4 animate-spin" />
            Uploading... {uploadProgress}%
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-gray-200">
            <div
              className="h-full rounded-full bg-blue-600 transition-all"
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          <AlertCircle className="h-4 w-4 flex-shrink-0" />
          {error}
          <button onClick={() => setError(null)} className="ml-auto">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Document list */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="border-b px-5 py-3">
          <h3 className="text-sm font-semibold text-gray-900">
            Uploaded Documents ({documents.length})
          </h3>
        </div>
        {documents.length === 0 ? (
          <div className="flex items-center justify-center py-12 text-sm text-gray-400">
            No documents uploaded yet.
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-xs uppercase text-gray-500">
              <tr>
                <th className="px-5 py-2 text-left">Filename</th>
                <th className="px-3 py-2 text-left">Type</th>
                <th className="px-3 py-2 text-right">Pages</th>
                <th className="px-3 py-2 text-right">Size</th>
                <th className="px-3 py-2 text-center">Status</th>
                <th className="px-3 py-2 text-left">Uploaded</th>
              </tr>
            </thead>
            <tbody>
              {documents.map((doc) => (
                <tr key={doc.id} className="border-t border-gray-100 hover:bg-gray-50">
                  <td className="px-5 py-2">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-gray-400" />
                      <span className="font-medium">{doc.filename}</span>
                    </div>
                  </td>
                  <td className="px-3 py-2 text-gray-500">{doc.doc_type ?? "-"}</td>
                  <td className="px-3 py-2 text-right text-gray-500">
                    {doc.page_count ?? "-"}
                  </td>
                  <td className="px-3 py-2 text-right text-gray-500">
                    {formatBytes(doc.file_size_bytes)}
                  </td>
                  <td className="px-3 py-2 text-center">
                    <DocStatusBadge status={doc.status} />
                  </td>
                  <td className="px-3 py-2 text-gray-500">
                    {new Date(doc.created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
