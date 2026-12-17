import React from "react";

const ratingColors: Record<string, string> = {
  excellent: "bg-emerald-600",
  good: "bg-green-600",
  acceptable: "bg-yellow-600",
  watchlist: "bg-orange-600",
  substandard: "bg-red-600",
  doubtful: "bg-red-800",
  loss: "bg-gray-700",
};

const statusColors: Record<string, string> = {
  draft: "bg-gray-600",
  submitted: "bg-blue-600",
  in_review: "bg-yellow-600",
  analysis_complete: "bg-purple-600",
  decision_pending: "bg-orange-600",
  approved: "bg-emerald-600",
  declined: "bg-red-600",
  closed: "bg-gray-500",
  pending: "bg-yellow-600",
  conditionally_approved: "bg-amber-600",
  withdrawn: "bg-gray-500",
  expired: "bg-gray-700",
};

interface Props {
  value: string;
  type?: "rating" | "status";
}

export default function StatusBadge({ value, type = "status" }: Props) {
  const colorMap = type === "rating" ? ratingColors : statusColors;
  const bgColor = colorMap[value] || "bg-gray-600";

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded text-xs font-medium text-white ${bgColor}`}
    >
      {value.replace(/_/g, " ").toUpperCase()}
    </span>
  );
}
