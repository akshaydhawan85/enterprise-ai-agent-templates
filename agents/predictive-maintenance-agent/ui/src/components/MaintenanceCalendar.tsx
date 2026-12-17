import { useEffect, useState } from "react";
import type { WorkOrder } from "../types";
import { getWorkOrders } from "../api";

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

function getDaysInMonth(year: number, month: number): Date[] {
  const days: Date[] = [];
  const d = new Date(year, month, 1);
  while (d.getMonth() === month) {
    days.push(new Date(d));
    d.setDate(d.getDate() + 1);
  }
  return days;
}

export default function MaintenanceCalendar() {
  const [orders, setOrders] = useState<WorkOrder[]>([]);
  const [currentDate, setCurrentDate] = useState(new Date());

  useEffect(() => {
    getWorkOrders({ status: "scheduled" })
      .then(setOrders)
      .catch(() => {});
  }, []);

  const year = currentDate.getFullYear();
  const month = currentDate.getMonth();
  const days = getDaysInMonth(year, month);
  const firstDayOfWeek = days[0].getDay();

  const ordersByDate: Record<string, WorkOrder[]> = {};
  for (const wo of orders) {
    if (wo.scheduled_start) {
      const key = new Date(wo.scheduled_start).toISOString().split("T")[0];
      (ordersByDate[key] ??= []).push(wo);
    }
  }

  const prevMonth = () => setCurrentDate(new Date(year, month - 1, 1));
  const nextMonth = () => setCurrentDate(new Date(year, month + 1, 1));

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Maintenance Calendar</h2>

      <div className="bg-white rounded-lg shadow p-4">
        {/* Header */}
        <div className="flex items-center justify-between mb-4">
          <button onClick={prevMonth} className="px-3 py-1 border rounded hover:bg-gray-50">
            Prev
          </button>
          <h3 className="text-lg font-semibold">
            {currentDate.toLocaleString("default", { month: "long", year: "numeric" })}
          </h3>
          <button onClick={nextMonth} className="px-3 py-1 border rounded hover:bg-gray-50">
            Next
          </button>
        </div>

        {/* Day headers */}
        <div className="grid grid-cols-7 gap-1 mb-1">
          {DAYS.map((d) => (
            <div key={d} className="text-center text-xs font-medium text-gray-500 py-1">
              {d}
            </div>
          ))}
        </div>

        {/* Calendar grid */}
        <div className="grid grid-cols-7 gap-1">
          {/* Empty cells before first day */}
          {Array.from({ length: firstDayOfWeek }).map((_, i) => (
            <div key={`empty-${i}`} className="h-24 bg-gray-50 rounded" />
          ))}

          {days.map((day) => {
            const key = day.toISOString().split("T")[0];
            const dayOrders = ordersByDate[key] || [];
            const isToday = key === new Date().toISOString().split("T")[0];

            return (
              <div
                key={key}
                className={`h-24 border rounded p-1 overflow-hidden ${
                  isToday ? "border-brand-500 bg-blue-50" : "border-gray-200"
                }`}
              >
                <div className={`text-xs font-medium ${isToday ? "text-brand-600" : "text-gray-600"}`}>
                  {day.getDate()}
                </div>
                {dayOrders.map((wo) => (
                  <div
                    key={wo.id}
                    className="mt-0.5 px-1 py-0.5 rounded text-xs truncate bg-purple-100 text-purple-800"
                    title={wo.title}
                  >
                    {wo.title}
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      </div>

      {/* Upcoming scheduled */}
      <div className="mt-6 bg-white rounded-lg shadow p-4">
        <h3 className="text-sm font-medium text-gray-700 mb-3">Upcoming Scheduled Maintenance</h3>
        {orders.length === 0 ? (
          <p className="text-gray-400 text-sm">No scheduled maintenance</p>
        ) : (
          <div className="space-y-2">
            {orders.slice(0, 10).map((wo) => (
              <div key={wo.id} className="flex items-center justify-between p-2 border rounded">
                <div>
                  <div className="text-sm font-medium">{wo.title}</div>
                  <div className="text-xs text-gray-500">
                    {wo.scheduled_start ? new Date(wo.scheduled_start).toLocaleDateString() : "TBD"}
                    {wo.estimated_downtime_hours && ` | ${wo.estimated_downtime_hours}h downtime`}
                  </div>
                </div>
                <span className="text-xs bg-purple-100 text-purple-700 px-2 py-1 rounded">
                  {wo.maintenance_strategy ?? "N/A"}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
