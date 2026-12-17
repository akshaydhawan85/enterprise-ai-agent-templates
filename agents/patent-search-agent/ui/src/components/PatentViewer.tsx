import React, { useState } from "react";
import { useParams } from "react-router-dom";

interface ClaimNode {
  number: number;
  type: "independent" | "dependent";
  text: string;
  children: ClaimNode[];
}

const SAMPLE_CLAIMS: ClaimNode[] = [
  {
    number: 1, type: "independent",
    text: "A method for secure data transmission comprising: encrypting data using a first key; transmitting the encrypted data over a network; receiving an acknowledgment signal; and decrypting a response using a second key.",
    children: [
      { number: 2, type: "dependent", text: "The method of claim 1, wherein the first key is an AES-256 key.", children: [] },
      { number: 3, type: "dependent", text: "The method of claim 1, wherein the network is a wireless network conforming to IEEE 802.11.", children: [
        { number: 4, type: "dependent", text: "The method of claim 3, wherein the wireless network uses WPA3 encryption.", children: [] },
      ]},
    ],
  },
  {
    number: 5, type: "independent",
    text: "A system for secure data transmission comprising: a processor; a memory storing instructions that, when executed, cause the processor to perform the method of claim 1.",
    children: [
      { number: 6, type: "dependent", text: "The system of claim 5, further comprising a hardware security module.", children: [] },
    ],
  },
];

function ClaimTree({ node, depth = 0 }: { node: ClaimNode; depth?: number }) {
  const [expanded, setExpanded] = useState(true);
  return (
    <div className={`ml-${depth > 0 ? 6 : 0}`} style={{ marginLeft: depth * 24 }}>
      <div className={`mb-2 rounded border p-3 ${node.type === "independent" ? "bg-patent-50 border-patent-200" : "bg-white"}`}>
        <div className="flex items-center gap-2">
          {node.children.length > 0 && (
            <button className="text-gray-400 hover:text-gray-600" onClick={() => setExpanded(!expanded)}>
              {expanded ? "[-]" : "[+]"}
            </button>
          )}
          <span className={`rounded px-2 py-0.5 text-xs font-semibold ${node.type === "independent" ? "bg-patent-200 text-patent-800" : "bg-gray-200 text-gray-700"}`}>
            Claim {node.number}
          </span>
          <span className="text-xs text-gray-400">{node.type}</span>
        </div>
        <p className="mt-1 text-sm">{node.text}</p>
      </div>
      {expanded && node.children.map((child) => <ClaimTree key={child.number} node={child} depth={depth + 1} />)}
    </div>
  );
}

export default function PatentViewer() {
  const { id } = useParams<{ id: string }>();
  const [tab, setTab] = useState<"claims" | "abstract" | "description">("claims");

  return (
    <div>
      <h1 className="mb-2 text-2xl font-bold">Patent Viewer</h1>
      <p className="mb-6 font-mono text-gray-500">{id || "US10,123,456"}</p>

      <div className="mb-4 flex gap-2 border-b">
        {(["claims", "abstract", "description"] as const).map((t) => (
          <button
            key={t}
            className={`px-4 py-2 text-sm font-medium ${tab === t ? "border-b-2 border-patent-600 text-patent-600" : "text-gray-500 hover:text-gray-700"}`}
            onClick={() => setTab(t)}
          >
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {tab === "claims" && (
        <div className="rounded-lg bg-white p-6 shadow">
          <h2 className="mb-4 text-lg font-semibold">Claim Tree</h2>
          {SAMPLE_CLAIMS.map((claim) => <ClaimTree key={claim.number} node={claim} />)}
        </div>
      )}

      {tab === "abstract" && (
        <div className="rounded-lg bg-white p-6 shadow">
          <h2 className="mb-4 text-lg font-semibold">Abstract</h2>
          <p className="text-sm leading-relaxed">
            A method and system for secure data transmission over wireless networks. The invention provides
            a dual-key encryption mechanism that enhances security during data transit. The method includes
            encrypting data using a first key, transmitting the encrypted data over a network, receiving
            acknowledgment signals, and decrypting responses using a second key. The system implements this
            method using a processor with a hardware security module for enhanced cryptographic operations.
          </p>
        </div>
      )}

      {tab === "description" && (
        <div className="rounded-lg bg-white p-6 shadow">
          <h2 className="mb-4 text-lg font-semibold">Description</h2>
          <p className="text-sm text-gray-500">Full patent description would be loaded from the patent database.</p>
        </div>
      )}
    </div>
  );
}
