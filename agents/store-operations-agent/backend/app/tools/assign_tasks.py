"""Tool: Generate and prioritize daily task list for a store."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.services.task_manager import TaskManager


class AssignTasksTool:
    """Generates and prioritizes daily tasks, auto-assigning to available team members."""

    name = "assign_tasks"

    def __init__(self, db: AsyncSession):
        self.db = db

    def get_definition(self) -> Dict[str, Any]:
        return {
            "toolSpec": {
                "name": self.name,
                "description": (
                    "Generate and prioritize a daily task list for a store. "
                    "Creates opening, operations, merchandising, and closing tasks based on templates and triggers. "
                    "Auto-assigns tasks to available team members based on role and workload balance. "
                    "Triggered tasks are generated from events like inventory discrepancies, unresolved shrinkage, "
                    "new shipments, or upcoming markdown dates. "
                    "Each task is scored by urgency (due date proximity, priority level) and impact (sales effect, compliance)."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "store_id": {
                                "type": "string",
                                "description": "UUID of the store",
                            },
                            "target_date": {
                                "type": "string",
                                "description": "Date to generate tasks for in YYYY-MM-DD format (default: today)",
                            },
                        },
                        "required": ["store_id"],
                    }
                },
            }
        }

    async def execute(self, tool_input: Dict[str, Any], user: Optional[CurrentUser] = None) -> Dict[str, Any]:
        store_id = uuid.UUID(tool_input["store_id"])
        target = date.fromisoformat(tool_input["target_date"]) if tool_input.get("target_date") else date.today()

        task_mgr = TaskManager(self.db)
        tasks = await task_mgr.generate_daily_tasks(store_id=store_id, target_date=target)

        task_list = []
        for t in tasks:
            task_list.append({
                "title": t.title,
                "category": t.category.value,
                "priority": t.priority.value,
                "assigned_to": str(t.assigned_to) if t.assigned_to else None,
                "urgency_score": t.urgency_score,
                "impact_score": t.impact_score,
                "compliance_required": t.compliance_required,
                "requires_photo": t.requires_photo,
            })

        # Get completion stats for context
        stats = await task_mgr.get_task_completion_stats(
            store_id=store_id,
            date_from=target - __import__("datetime").timedelta(days=7),
            date_to=target,
        )

        return {
            "tasks_generated": len(tasks),
            "tasks": task_list,
            "recent_completion_stats": stats,
        }
