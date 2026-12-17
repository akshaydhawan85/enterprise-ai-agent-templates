import React, { useEffect, useState } from "react";
import { getCampaigns, createCampaign, launchCampaign, pauseCampaign, getCampaignROI } from "../api";
import type { Campaign, CampaignROI, PaginatedResponse } from "../types";

export default function CampaignManager() {
  const [campaigns, setCampaigns] = useState<PaginatedResponse<Campaign> | null>(null);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [selectedROI, setSelectedROI] = useState<CampaignROI | null>(null);

  // Create form state
  const [newName, setNewName] = useState("");
  const [newChannel, setNewChannel] = useState("email");
  const [newBudget, setNewBudget] = useState("1000");
  const [newControlPct, setNewControlPct] = useState("0.1");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    loadCampaigns();
  }, [statusFilter]);

  async function loadCampaigns() {
    setLoading(true);
    try {
      const data = await getCampaigns(1, 20, statusFilter || undefined);
      setCampaigns(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setCreating(true);
    try {
      await createCampaign({
        name: newName,
        channel: newChannel,
        budget: Number(newBudget),
        control_pct: Number(newControlPct),
      });
      setShowCreate(false);
      setNewName("");
      await loadCampaigns();
    } catch (err) {
      console.error(err);
    } finally {
      setCreating(false);
    }
  }

  async function handleLaunch(id: string) {
    try {
      await launchCampaign(id);
      await loadCampaigns();
    } catch (err) {
      console.error(err);
    }
  }

  async function handlePause(id: string) {
    try {
      await pauseCampaign(id);
      await loadCampaigns();
    } catch (err) {
      console.error(err);
    }
  }

  async function handleViewROI(id: string) {
    try {
      const roi = await getCampaignROI(id);
      setSelectedROI(roi);
    } catch (err) {
      console.error(err);
    }
  }

  const statusStyles: Record<string, string> = {
    draft: "bg-gray-100 text-gray-600",
    scheduled: "bg-blue-100 text-blue-700",
    active: "bg-green-100 text-green-700",
    paused: "bg-yellow-100 text-yellow-700",
    completed: "bg-purple-100 text-purple-700",
    cancelled: "bg-red-100 text-red-600",
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-gray-800">Campaign Manager</h2>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm"
        >
          {showCreate ? "Cancel" : "New Campaign"}
        </button>
      </div>

      {/* Create Form */}
      {showCreate && (
        <form onSubmit={handleCreate} className="bg-white rounded-xl shadow p-5 mb-6">
          <h3 className="font-semibold text-gray-700 mb-4">Create Campaign</h3>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-sm text-gray-600 mb-1">Campaign Name</label>
              <input type="text" value={newName} onChange={(e) => setNewName(e.target.value)} required className="w-full border rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm text-gray-600 mb-1">Channel</label>
              <select value={newChannel} onChange={(e) => setNewChannel(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm">
                <option value="email">Email</option>
                <option value="sms">SMS</option>
                <option value="push">Push Notification</option>
                <option value="direct_mail">Direct Mail</option>
              </select>
            </div>
            <div>
              <label className="block text-sm text-gray-600 mb-1">Budget ($)</label>
              <input type="number" value={newBudget} onChange={(e) => setNewBudget(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" />
            </div>
            <div className="flex items-end">
              <button type="submit" disabled={creating} className="w-full px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 text-sm disabled:opacity-50">
                {creating ? "Creating..." : "Create"}
              </button>
            </div>
          </div>
        </form>
      )}

      {/* Status filters */}
      <div className="mb-4 flex gap-2">
        {["", "draft", "active", "paused", "completed"].map((s) => (
          <button
            key={s}
            onClick={() => setStatusFilter(s)}
            className={`px-3 py-1.5 rounded-lg text-sm transition ${statusFilter === s ? "bg-gray-800 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"}`}
          >
            {s ? s.charAt(0).toUpperCase() + s.slice(1) : "All"}
          </button>
        ))}
      </div>

      {/* Campaign Table */}
      {loading ? (
        <div className="text-center py-8 text-gray-400">Loading campaigns...</div>
      ) : (
        <div className="bg-white rounded-xl shadow">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-gray-600 uppercase text-xs">
              <tr>
                <th className="px-4 py-3 text-left">Name</th>
                <th className="px-4 py-3 text-center">Status</th>
                <th className="px-4 py-3 text-center">Channel</th>
                <th className="px-4 py-3 text-right">Budget</th>
                <th className="px-4 py-3 text-right">Targets</th>
                <th className="px-4 py-3 text-right">Control %</th>
                <th className="px-4 py-3 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {campaigns?.items.map((c) => (
                <tr key={c.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium text-gray-800">{c.name}</td>
                  <td className="px-4 py-3 text-center">
                    <span className={`px-2 py-1 rounded-full text-xs font-medium ${statusStyles[c.status] || ""}`}>
                      {c.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-center text-gray-600">{c.channel}</td>
                  <td className="px-4 py-3 text-right text-gray-700">${c.budget.toLocaleString()}</td>
                  <td className="px-4 py-3 text-right text-gray-600">{c.target_count.toLocaleString()}</td>
                  <td className="px-4 py-3 text-right text-gray-600">{(c.control_pct * 100).toFixed(0)}%</td>
                  <td className="px-4 py-3 text-center">
                    <div className="flex gap-1 justify-center">
                      {(c.status === "draft" || c.status === "scheduled") && (
                        <button onClick={() => handleLaunch(c.id)} className="text-xs bg-green-100 text-green-700 px-2 py-1 rounded hover:bg-green-200">
                          Launch
                        </button>
                      )}
                      {c.status === "active" && (
                        <button onClick={() => handlePause(c.id)} className="text-xs bg-yellow-100 text-yellow-700 px-2 py-1 rounded hover:bg-yellow-200">
                          Pause
                        </button>
                      )}
                      <button onClick={() => handleViewROI(c.id)} className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded hover:bg-blue-200">
                        ROI
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {campaigns?.items.length === 0 && (
            <p className="p-8 text-center text-gray-400">No campaigns found.</p>
          )}
        </div>
      )}

      {/* ROI Modal */}
      {selectedROI && (
        <div className="fixed inset-0 bg-black bg-opacity-40 flex items-center justify-center z-50" onClick={() => setSelectedROI(null)}>
          <div className="bg-white rounded-xl shadow-2xl p-6 w-[600px] max-h-[80vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-lg font-bold text-gray-800">Campaign ROI: {selectedROI.campaign_name}</h3>
              <button onClick={() => setSelectedROI(null)} className="text-gray-400 hover:text-gray-600">&times;</button>
            </div>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div className="bg-gray-50 rounded-lg p-3">
                <p className="text-gray-500">Open Rate</p>
                <p className="text-xl font-bold">{(selectedROI.open_rate * 100).toFixed(1)}%</p>
              </div>
              <div className="bg-gray-50 rounded-lg p-3">
                <p className="text-gray-500">Click Rate</p>
                <p className="text-xl font-bold">{(selectedROI.click_rate * 100).toFixed(1)}%</p>
              </div>
              <div className="bg-gray-50 rounded-lg p-3">
                <p className="text-gray-500">Conversion Rate</p>
                <p className="text-xl font-bold">{(selectedROI.conversion_rate * 100).toFixed(2)}%</p>
              </div>
              <div className="bg-gray-50 rounded-lg p-3">
                <p className="text-gray-500">Incremental Lift</p>
                <p className={`text-xl font-bold ${selectedROI.incremental_lift > 0 ? "text-green-600" : "text-red-600"}`}>
                  {(selectedROI.incremental_lift * 100).toFixed(2)}%
                </p>
              </div>
              <div className="bg-green-50 rounded-lg p-3">
                <p className="text-gray-500">Total Revenue</p>
                <p className="text-xl font-bold text-green-700">${selectedROI.total_revenue.toLocaleString()}</p>
              </div>
              <div className={`rounded-lg p-3 ${selectedROI.roi_pct >= 0 ? "bg-green-50" : "bg-red-50"}`}>
                <p className="text-gray-500">ROI</p>
                <p className={`text-xl font-bold ${selectedROI.roi_pct >= 0 ? "text-green-700" : "text-red-700"}`}>
                  {selectedROI.roi_pct.toFixed(1)}%
                </p>
              </div>
              <div className="bg-gray-50 rounded-lg p-3">
                <p className="text-gray-500">Cost Per Acquisition</p>
                <p className="text-xl font-bold">${selectedROI.cost_per_acquisition.toFixed(2)}</p>
              </div>
              <div className="bg-gray-50 rounded-lg p-3">
                <p className="text-gray-500">Treatment vs Control</p>
                <p className="text-sm mt-1">
                  Treatment: {(selectedROI.treatment_conversion_rate * 100).toFixed(2)}%
                  <br />
                  Control: {(selectedROI.control_conversion_rate * 100).toFixed(2)}%
                </p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
