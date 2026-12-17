import { useEffect, useState } from "react";
import type { WorkOrder, WorkOrderPriority, WorkOrderStatus } from "../types";
import { getWorkOrders, createWorkOrder, updateWorkOrder, completeWorkOrder } from "../api";

const PRIORITY_COLORS: Record<WorkOrderPriority, string> = {
  low: "bg-gray-100 text-gray-700",
  medium: "bg-blue-100 text-blue-700",
  high: "bg-yellow-100 text-yellow-700",
  urgent: "bg-orange-100 text-orange-700",
  emergency: "bg-red-100 text-red-700",
};

const STATUS_COLORS: Record<WorkOrderStatus, string> = {
  draft: "bg-gray-100 text-gray-700",
  pending: "bg-yellow-100 text-yellow-700",
  scheduled: "bg-blue-100 text-blue-700",
  in_progress: "bg-purple-100 text-purple-700",
  completed: "bg-green-100 text-green-700",
  cancelled: "bg-red-100 text-red-700",
};

export default function WorkOrderManager() {
  const [orders, setOrders] = useState<WorkOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);

  useEffect(() => {
    const params: Record<string, string> = {};
    if (statusFilter) params["status"] = statusFilter;
    getWorkOrders(params)
      .then(setOrders)
      .finally(() => setLoading(false));
  }, [statusFilter]);

  const handleStatusChange = async (id: string, newStatus: WorkOrderStatus) => {
    if (newStatus === "completed") {
      await completeWorkOrder(id, { status: newStatus });
    } else {
      await updateWorkOrder(id, { status: newStatus });
    }
    setOrders((prev) => prev.map((o) => (o.id === id ? { ...o, status: newStatus } : o)));
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">Work Orders</h2>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="px-4 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700"
        >
          {showCreate ? "Cancel" : "Create Work Order"}
        </button>
      </div>

      {/* Status filters */}
      <div className="flex gap-2 mb-6 flex-wrap">
        {["", "draft", "pending", "scheduled", "in_progress", "completed"].map((s) => (
          <button
            key={s}
            onClick={() => setStatusFilter(s)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              statusFilter === s ? "bg-brand-600 text-white" : "bg-white text-gray-600 hover:bg-gray-50"
            }`}
          >
            {s || "All"}
          </button>
        ))}
      </div>

      {loading && <p className="text-gray-400">Loading work orders...</p>}

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Title</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Priority</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Strategy</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Scheduled</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Est. Cost</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {orders.map((wo) => (
              <tr key={wo.id} className="hover:bg-gray-50">
                <td className="px-4 py-3">
                  <div className="text-sm font-medium">{wo.title}</div>
                  <div className="text-xs text-gray-500">{wo.description?.slice(0, 60)}</div>
                </td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded text-xs font-medium ${STATUS_COLORS[wo.status]}`}>
                    {wo.status.replace("_", " ")}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded text-xs font-medium ${PRIORITY_COLORS[wo.priority]}`}>
                    {wo.priority}
                  </span>
                </td>
                <td className="px-4 py-3 text-sm capitalize">{wo.maintenance_strategy ?? "N/A"}</td>
                <td className="px-4 py-3 text-sm">
                  {wo.scheduled_start ? new Date(wo.scheduled_start).toLocaleDateString() : "--"}
                </td>
                <td className="px-4 py-3 text-sm">
                  {wo.estimated_cost != null ? `$${wo.estimated_cost.toLocaleString()}` : "--"}
                </td>
                <td className="px-4 py-3">
                  <select
                    value={wo.status}
                    onChange={(e) => handleStatusChange(wo.id, e.target.value as WorkOrderStatus)}
                    className="text-xs border rounded px-2 py-1"
                  >
                    <option value="draft">Draft</option>
                    <option value="pending">Pending</option>
                    <option value="scheduled">Scheduled</option>
                    <option value="in_progress">In Progress</option>
                    <option value="completed">Completed</option>
                    <option value="cancelled">Cancelled</option>
                  </select>
                </td>
              </tr>
            ))}
            {orders.length === 0 && !loading && (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-gray-400">
                  No work orders found
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
