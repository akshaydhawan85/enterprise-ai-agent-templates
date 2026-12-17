import { useParams } from "react-router-dom";
import { useState } from "react";

/** Entity graph visualization placeholder. In production, use D3.js or react-force-graph. */
export default function EntityGraph() {
  const { matterId } = useParams<{ matterId: string }>();
  const [filterType, setFilterType] = useState<string>("all");

  // Mock data -- in production, fetched from backend /entities endpoint
  const mockEntities = [
    { name: "John Smith", type: "person", mentions: 45 },
    { name: "Jane Doe", type: "person", mentions: 38 },
    { name: "Acme Corp", type: "organization", mentions: 67 },
    { name: "Smith & Associates LLP", type: "organization", mentions: 23 },
    { name: "$2.5 million", type: "monetary", mentions: 12 },
    { name: "March 15, 2024", type: "date", mentions: 8 },
  ];

  const mockRelationships = [
    { source: "John Smith", target: "Acme Corp", type: "works_at", count: 15 },
    { source: "John Smith", target: "Jane Doe", type: "communicated_with", count: 32 },
    { source: "Jane Doe", target: "Smith & Associates LLP", type: "communicated_with", count: 18 },
  ];

  const filtered = filterType === "all" ? mockEntities : mockEntities.filter((e) => e.type === filterType);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">Entity Relationships</h2>
        <div className="flex gap-2">
          {["all", "person", "organization", "monetary", "date"].map((t) => (
            <button
              key={t}
              onClick={() => setFilterType(t)}
              className={`px-3 py-1 rounded text-xs capitalize ${filterType === t ? "bg-navy-900 text-white" : "bg-gray-200"}`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Entity list */}
        <div className="bg-white rounded-lg shadow p-4">
          <h3 className="font-semibold text-sm mb-3">Top Entities</h3>
          <div className="space-y-2">
            {filtered.map((e) => (
              <div key={e.name} className="flex items-center justify-between p-2 rounded hover:bg-gray-50">
                <div>
                  <p className="text-sm font-medium">{e.name}</p>
                  <p className="text-[10px] text-gray-500 capitalize">{e.type}</p>
                </div>
                <span className="text-xs bg-blue-50 text-blue-700 px-2 py-0.5 rounded">
                  {e.mentions} mentions
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Relationship list */}
        <div className="bg-white rounded-lg shadow p-4">
          <h3 className="font-semibold text-sm mb-3">Key Relationships</h3>
          <div className="space-y-2">
            {mockRelationships.map((r, i) => (
              <div key={i} className="p-2 rounded hover:bg-gray-50 text-sm">
                <span className="font-medium">{r.source}</span>
                <span className="mx-2 text-gray-400">--{r.type.replace("_", " ")}--</span>
                <span className="font-medium">{r.target}</span>
                <span className="ml-2 text-xs text-gray-400">({r.count} docs)</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Placeholder for actual graph visualization */}
      <div className="bg-white rounded-lg shadow p-8 text-center text-gray-400">
        <p className="text-lg">Force-directed graph visualization</p>
        <p className="text-sm mt-1">In production, rendered with D3.js or react-force-graph</p>
        <div className="mt-4 p-8 border-2 border-dashed border-gray-200 rounded-lg">
          <p className="text-xs">Graph canvas: {filtered.length} entities, {mockRelationships.length} relationships</p>
        </div>
      </div>
    </div>
  );
}
