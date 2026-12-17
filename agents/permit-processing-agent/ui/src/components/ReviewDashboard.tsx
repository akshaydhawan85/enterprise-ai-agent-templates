import { useReviews } from "../hooks/useReviews";
import type { ReviewStatus, ReviewDiscipline } from "../types";

const statusStyles: Record<string, string> = {
  pending: "bg-yellow-100 text-yellow-800",
  in_progress: "bg-blue-100 text-blue-800",
  approved: "bg-green-100 text-green-800",
  corrections_required: "bg-orange-100 text-orange-800",
  denied: "bg-red-100 text-red-800",
};

const disciplineLabels: Record<string, string> = {
  structural: "Structural",
  fire: "Fire/Life Safety",
  electrical: "Electrical",
  plumbing: "Plumbing",
  mechanical: "Mechanical",
  zoning: "Zoning",
  environmental: "Environmental",
  accessibility: "Accessibility/ADA",
  energy: "Energy Code",
};

export default function ReviewDashboard() {
  const { reviews, loading } = useReviews();

  const pendingCount = reviews.filter((r) => r.status === "pending").length;
  const inProgressCount = reviews.filter((r) => r.status === "in_progress").length;
  const completedCount = reviews.filter((r) => ["approved", "denied", "corrections_required"].includes(r.status)).length;

  return (
    <div>
      <h2 className="text-2xl font-bold text-gov-900 mb-6">Plan Review Dashboard</h2>

      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Pending</p>
          <p className="text-3xl font-bold text-yellow-600">{pendingCount}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">In Progress</p>
          <p className="text-3xl font-bold text-blue-600">{inProgressCount}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Completed</p>
          <p className="text-3xl font-bold text-green-600">{completedCount}</p>
        </div>
      </div>

      {loading ? (
        <p className="text-gray-500">Loading reviews...</p>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gov-50 text-gov-700">
              <tr>
                <th className="px-4 py-3 text-left">Discipline</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-left">Cycle</th>
                <th className="px-4 py-3 text-left">Assigned</th>
                <th className="px-4 py-3 text-left">Corrections</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {reviews.map((rev) => (
                <tr key={rev.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium">{disciplineLabels[rev.discipline] || rev.discipline}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusStyles[rev.status] || ""}`}>
                      {rev.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3">{rev.cycle_number}</td>
                  <td className="px-4 py-3 text-gray-500">{rev.assigned_at ? new Date(rev.assigned_at).toLocaleDateString() : "-"}</td>
                  <td className="px-4 py-3 text-gray-500">{rev.correction_items?.length || 0} items</td>
                </tr>
              ))}
              {reviews.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-400">No reviews in queue</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
