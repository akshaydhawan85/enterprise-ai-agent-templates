import React, { useEffect, useState } from "react";
import { fetchSchedules, fetchEmployees, generateSchedule, publishSchedules } from "../api";
import type { Employee, GenerateScheduleResult, Schedule } from "../types";

interface Props {
  storeId: string;
}

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const SHIFT_COLORS: Record<string, string> = {
  opening: "bg-blue-100 text-blue-800 border-blue-200",
  mid: "bg-green-100 text-green-800 border-green-200",
  closing: "bg-purple-100 text-purple-800 border-purple-200",
  split: "bg-amber-100 text-amber-800 border-amber-200",
};

export function ScheduleView({ storeId }: Props) {
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [weekStart, setWeekStart] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() - d.getDay() + 1);
    return d.toISOString().split("T")[0];
  });
  const [generating, setGenerating] = useState(false);
  const [genResult, setGenResult] = useState<GenerateScheduleResult | null>(null);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const [sched, emps] = await Promise.all([
        fetchSchedules(storeId, weekStart),
        fetchEmployees(storeId),
      ]);
      setSchedules(sched);
      setEmployees(emps);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [storeId, weekStart]);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const result = await generateSchedule(storeId, weekStart);
      setGenResult(result);
      await loadData();
    } catch (err) {
      console.error(err);
    } finally {
      setGenerating(false);
    }
  };

  const handlePublish = async () => {
    try {
      await publishSchedules(storeId, weekStart);
      await loadData();
    } catch (err) {
      console.error(err);
    }
  };

  const employeeMap = new Map(employees.map((e) => [e.id, e]));
  const weekDates = DAYS.map((_, i) => {
    const d = new Date(weekStart);
    d.setDate(d.getDate() + i);
    return d.toISOString().split("T")[0];
  });

  // Group schedules by employee
  const byEmployee = new Map<string, Schedule[]>();
  schedules.forEach((s) => {
    const list = byEmployee.get(s.employee_id) || [];
    list.push(s);
    byEmployee.set(s.employee_id, list);
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900">Weekly Schedule</h2>
        <div className="flex items-center gap-3">
          <label className="text-sm text-gray-500">Week of:</label>
          <input
            type="date"
            value={weekStart}
            onChange={(e) => setWeekStart(e.target.value)}
            className="text-sm border border-gray-300 rounded-md px-3 py-1.5"
          />
          <button
            onClick={handleGenerate}
            disabled={generating}
            className="px-4 py-2 bg-primary-600 text-white rounded-md text-sm hover:bg-primary-700 disabled:opacity-50"
          >
            {generating ? "Generating..." : "Auto-Generate"}
          </button>
          <button
            onClick={handlePublish}
            className="px-4 py-2 bg-green-600 text-white rounded-md text-sm hover:bg-green-700"
          >
            Publish
          </button>
        </div>
      </div>

      {genResult && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 text-sm">
          <p className="font-medium text-blue-900">Schedule Generated</p>
          <div className="mt-2 grid grid-cols-4 gap-4 text-blue-800">
            <div>Shifts: {genResult.schedules_created}</div>
            <div>Total Hours: {genResult.total_hours}</div>
            <div>Labor Cost: ${genResult.labor_cost.toLocaleString()}</div>
            <div>Labor %: {genResult.labor_pct_of_sales}%</div>
          </div>
          {genResult.compliance_warnings.length > 0 && (
            <div className="mt-2">
              <p className="font-medium text-amber-700">Compliance Warnings:</p>
              <ul className="list-disc ml-5 text-amber-600">
                {genResult.compliance_warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {loading ? (
        <p className="text-gray-400">Loading schedule...</p>
      ) : (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-2 text-left text-gray-500 font-medium w-48">Employee</th>
                {weekDates.map((d, i) => (
                  <th key={d} className="px-2 py-2 text-center text-gray-500 font-medium min-w-[120px]">
                    <div>{DAYS[i]}</div>
                    <div className="text-xs font-normal">{d}</div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Array.from(byEmployee.entries()).map(([empId, empSchedules]) => {
                const emp = employeeMap.get(empId);
                return (
                  <tr key={empId} className="border-t border-gray-100">
                    <td className="px-4 py-2">
                      <div className="font-medium text-gray-900">
                        {emp ? `${emp.first_name} ${emp.last_name}` : empId.slice(0, 8)}
                      </div>
                      <div className="text-xs text-gray-400">{emp?.role.replace("_", " ")}</div>
                    </td>
                    {weekDates.map((date) => {
                      const dayShifts = empSchedules.filter((s) => s.schedule_date === date);
                      return (
                        <td key={date} className="px-2 py-2 text-center">
                          {dayShifts.map((s) => (
                            <div
                              key={s.id}
                              className={`inline-block px-2 py-1 rounded text-xs border ${
                                SHIFT_COLORS[s.shift_type] || "bg-gray-100"
                              }`}
                            >
                              <div className="font-medium">{s.shift_type}</div>
                              <div>
                                {s.start_time.slice(0, 5)}-{s.end_time.slice(0, 5)}
                              </div>
                            </div>
                          ))}
                          {dayShifts.length === 0 && <span className="text-gray-300">--</span>}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
              {byEmployee.size === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-gray-400">
                    No schedules for this week. Click Auto-Generate to create one.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
