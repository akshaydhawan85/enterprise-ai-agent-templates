import React, { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import * as api from "../api";
import type { CrewType, CrewTypeInfo, Project } from "../types";

const CREW_TYPES: CrewTypeInfo[] = [
  {
    id: "market_research",
    name: "Market Research",
    description:
      "Comprehensive market analysis with TAM/SAM/SOM sizing, growth projections, Porter's Five Forces, and executive reporting.",
    agents: [
      { role: "Senior Market Data Analyst", purpose: "Collect and validate market data from multiple sources" },
      { role: "Chief Market Analyst", purpose: "Size the market, calculate TAM/SAM/SOM, analyse growth" },
      { role: "Executive Report Writer", purpose: "Synthesise findings into a polished executive report" },
    ],
    tasks: 4,
    process: "sequential",
  },
  {
    id: "competitive_intel",
    name: "Competitive Intelligence",
    description:
      "Competitor profiling, SWOT analysis, technology assessment, and battle card generation for the sales team.",
    agents: [
      { role: "Senior Market Data Analyst", purpose: "Gather competitive data from public sources and news" },
      { role: "Senior Competitive Intelligence Analyst", purpose: "Profile competitors, build SWOT analyses" },
      { role: "Chief Technology Scout", purpose: "Assess competitor technology stacks and patents" },
      { role: "Executive Report Writer", purpose: "Create competitive battle cards" },
    ],
    tasks: 4,
    process: "sequential",
  },
  {
    id: "strategy",
    name: "Strategic Advisory",
    description:
      "Strategic option development using Ansoff/BCG/Value Chain frameworks with financial modelling and risk assessment. Uses hierarchical delegation.",
    agents: [
      { role: "Chief Strategy Advisor", purpose: "Develop strategic options and manage the crew" },
      { role: "Senior Financial Analyst", purpose: "Build DCF models, scenario analysis" },
      { role: "Chief Risk Analyst", purpose: "Identify and score strategic risks" },
    ],
    tasks: 3,
    process: "hierarchical",
  },
  {
    id: "due_diligence",
    name: "M&A Due Diligence",
    description:
      "Full acquisition due diligence covering financial, market, technology, and risk workstreams with a buy/pass recommendation.",
    agents: [
      { role: "Senior Financial Analyst", purpose: "Revenue quality, normalised EBITDA, debt analysis" },
      { role: "Senior Industry Researcher", purpose: "Market position, competitive moat, industry dynamics" },
      { role: "Chief Technology Scout", purpose: "Tech stack, technical debt, IP evaluation" },
      { role: "Chief Risk Analyst", purpose: "Legal, regulatory, customer concentration" },
      { role: "Executive Report Writer", purpose: "Synthesis report with recommendation" },
    ],
    tasks: 5,
    process: "sequential",
  },
];

export default function CrewBuilder() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const [project, setProject] = useState<Project | null>(null);
  const [selected, setSelected] = useState<CrewTypeInfo>(CREW_TYPES[0]);
  const [launching, setLaunching] = useState(false);
  const [competitors, setCompetitors] = useState("");
  const [strategicContext, setStrategicContext] = useState("");

  useEffect(() => {
    if (projectId) {
      api.getProject(projectId).then(setProject).catch(console.error);
    }
  }, [projectId]);

  const handleLaunch = async () => {
    if (!projectId) return;
    setLaunching(true);
    try {
      const params: Record<string, unknown> = {};
      if (selected.id === "competitive_intel" && competitors.trim()) {
        params.competitors = competitors.split(",").map((c) => c.trim());
      }
      if (selected.id === "strategy" && strategicContext.trim()) {
        params.strategic_context = strategicContext;
      }

      const execution = await api.kickoffCrew(projectId, {
        crew_type: selected.id,
        process_type: selected.process,
        parameters: Object.keys(params).length > 0 ? params : undefined,
      });

      navigate(`/projects/${projectId}/crews/${execution.id}`);
    } catch (err) {
      console.error(err);
    } finally {
      setLaunching(false);
    }
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-1">Configure & Launch Crew</h1>
      {project && (
        <p className="text-gray-500 text-sm mb-6">
          Project: {project.name} ({project.industry} / {project.market})
        </p>
      )}

      {/* Crew type selector */}
      <div className="grid md:grid-cols-2 gap-4 mb-6">
        {CREW_TYPES.map((ct) => (
          <button
            key={ct.id}
            onClick={() => setSelected(ct)}
            className={`text-left p-4 rounded-lg border-2 transition ${
              selected.id === ct.id ? "border-brand-600 bg-brand-50" : "border-gray-200 bg-white hover:border-gray-300"
            }`}
          >
            <div className="flex justify-between items-start">
              <h3 className="font-semibold text-gray-900">{ct.name}</h3>
              <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">{ct.process}</span>
            </div>
            <p className="text-sm text-gray-600 mt-1">{ct.description}</p>
            <p className="text-xs text-gray-400 mt-2">
              {ct.agents.length} agents, {ct.tasks} tasks
            </p>
          </button>
        ))}
      </div>

      {/* Agent list for selected crew */}
      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <h2 className="font-semibold text-lg mb-4">Agents in {selected.name} Crew</h2>
        <div className="space-y-3">
          {selected.agents.map((agent, idx) => (
            <div key={idx} className="flex items-start space-x-3 p-3 bg-gray-50 rounded">
              <div className="w-8 h-8 bg-brand-100 text-brand-700 rounded-full flex items-center justify-center text-sm font-bold">
                {idx + 1}
              </div>
              <div>
                <p className="font-medium text-gray-900">{agent.role}</p>
                <p className="text-sm text-gray-500">{agent.purpose}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Crew-specific parameters */}
        {selected.id === "competitive_intel" && (
          <div className="mt-4">
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Competitors (comma-separated, optional)
            </label>
            <input
              value={competitors}
              onChange={(e) => setCompetitors(e.target.value)}
              className="w-full border rounded px-3 py-2"
              placeholder="Company A, Company B, Company C"
            />
          </div>
        )}
        {selected.id === "strategy" && (
          <div className="mt-4">
            <label className="block text-sm font-medium text-gray-700 mb-1">Strategic Context (optional)</label>
            <input
              value={strategicContext}
              onChange={(e) => setStrategicContext(e.target.value)}
              className="w-full border rounded px-3 py-2"
              placeholder="Evaluate European market entry opportunity"
            />
          </div>
        )}

        <button
          onClick={handleLaunch}
          disabled={launching}
          className="mt-6 bg-brand-600 text-white px-6 py-2 rounded hover:bg-brand-700 disabled:opacity-50 transition"
        >
          {launching ? "Launching..." : `Launch ${selected.name} Crew`}
        </button>
      </div>
    </div>
  );
}
