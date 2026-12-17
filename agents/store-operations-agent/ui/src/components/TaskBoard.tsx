import React, { useEffect, useState } from "react";
import clsx from "clsx";
import { fetchTasks, updateTask, generateDailyTasks } from "../api";
import type { Task, TaskStatus } from "../types";

interface Props {
  storeId: string;
}

const STATUS_COLUMNS: { key: TaskStatus; label: string; color: string }[] = [
  { key: "pending", label: "Pending", color: "bg-gray-50 border-gray-200" },
  { key: "in_progress", label: "In Progress", color: "bg-blue-50 border-blue-200" },
  { key: "completed", label: "Completed", color: "bg-green-50 border-green-200" },
  { key: "overdue", label: "Overdue", color: "bg-red-50 border-red-200" },
];

const PRIORITY_BADGES: Record<string, string> = {
  critical: "bg-red-100 text-red-800",
  high: "bg-orange-100 text-orange-800",
  medium: "bg-yellow-100 text-yellow-800",
  low: "bg-gray-100 text-gray-600",
};

const CATEGORY_BADGES: Record<string, string> = {
  opening: "bg-blue-50 text-blue-700",
  merchandising: "bg-purple-50 text-purple-700",
  operations: "bg-teal-50 text-teal-700",
  closing: "bg-indigo-50 text-indigo-700",
  safety: "bg-red-50 text-red-700",
  compliance: "bg-amber-50 text-amber-700",
};

export function TaskBoard({ storeId }: Props) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);

  const loadTasks = async () => {
    setLoading(true);
    try {
      const data = await fetchTasks(storeId);
      setTasks(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTasks();
  }, [storeId]);

  const moveTask = async (taskId: string, newStatus: TaskStatus) => {
    try {
      await updateTask(storeId, taskId, { status: newStatus });
      setTasks((prev) =>
        prev.map((t) => (t.id === taskId ? { ...t, status: newStatus } : t))
      );
    } catch (err) {
      console.error(err);
    }
  };

  const handleGenerateTasks = async () => {
    try {
      const result = await generateDailyTasks(storeId);
      await loadTasks();
      alert(`Generated ${result.tasks_generated} tasks`);
    } catch (err) {
      console.error(err);
    }
  };

  if (loading) return <p className="text-gray-400 p-4">Loading tasks...</p>;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900">Task Board</h2>
        <button
          onClick={handleGenerateTasks}
          className="px-4 py-2 bg-primary-600 text-white rounded-md text-sm hover:bg-primary-700"
        >
          Generate Daily Tasks
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {STATUS_COLUMNS.map((col) => {
          const columnTasks = tasks.filter((t) => t.status === col.key);
          return (
            <div key={col.key} className={`rounded-lg border p-3 ${col.color} min-h-[300px]`}>
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-medium text-gray-900 text-sm">{col.label}</h3>
                <span className="text-xs bg-white px-2 py-0.5 rounded-full text-gray-500">
                  {columnTasks.length}
                </span>
              </div>
              <div className="space-y-2">
                {columnTasks.map((task) => (
                  <div key={task.id} className="bg-white rounded-md shadow-sm border border-gray-200 p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-medium text-gray-900 leading-tight">{task.title}</p>
                      {task.compliance_required && (
                        <span className="text-xs bg-red-100 text-red-600 px-1 py-0.5 rounded flex-shrink-0">
                          REQ
                        </span>
                      )}
                    </div>
                    <div className="flex gap-1 mt-2 flex-wrap">
                      <span className={clsx("text-xs px-1.5 py-0.5 rounded", PRIORITY_BADGES[task.priority])}>
                        {task.priority}
                      </span>
                      <span className={clsx("text-xs px-1.5 py-0.5 rounded", CATEGORY_BADGES[task.category])}>
                        {task.category}
                      </span>
                    </div>
                    <div className="flex items-center justify-between mt-2">
                      <p className="text-xs text-gray-400">Due: {task.due_date}</p>
                      <div className="flex gap-1">
                        {col.key === "pending" && (
                          <button
                            onClick={() => moveTask(task.id, "in_progress")}
                            className="text-xs text-blue-600 hover:underline"
                          >
                            Start
                          </button>
                        )}
                        {col.key === "in_progress" && (
                          <button
                            onClick={() => moveTask(task.id, "completed")}
                            className="text-xs text-green-600 hover:underline"
                          >
                            Complete
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
                {columnTasks.length === 0 && (
                  <p className="text-xs text-gray-400 text-center py-4">No tasks</p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
