"""Tool: Generate an optimal labor schedule for a store."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.models import Store
from app.services.labor_scheduler import LaborScheduler


class GenerateScheduleTool:
    """Generates a demand-aligned weekly labor schedule."""

    name = "generate_schedule"

    def __init__(self, db: AsyncSession):
        self.db = db

    def get_definition(self) -> Dict[str, Any]:
        return {
            "toolSpec": {
                "name": self.name,
                "description": (
                    "Generate an optimal weekly labor schedule for a store. "
                    "Aligns staffing to forecasted traffic patterns, respects labor budget targets, "
                    "and enforces compliance rules (max hours, rest periods, break requirements, minor restrictions). "
                    "Returns schedule summary with total hours, labor cost, coverage by department, and compliance warnings."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "store_id": {
                                "type": "string",
                                "description": "UUID of the store to generate schedule for",
                            },
                            "week_start": {
                                "type": "string",
                                "description": "Start date of the week (Monday) in YYYY-MM-DD format",
                            },
                            "labor_budget_pct_override": {
                                "type": "number",
                                "description": "Optional override for the target labor % of sales (default uses store setting)",
                            },
                        },
                        "required": ["store_id", "week_start"],
                    }
                },
            }
        }

    async def execute(self, tool_input: Dict[str, Any], user: Optional[CurrentUser] = None) -> Dict[str, Any]:
        store_id = uuid.UUID(tool_input["store_id"])
        week_start = date.fromisoformat(tool_input["week_start"])
        budget_override = tool_input.get("labor_budget_pct_override")

        result = await self.db.execute(select(Store).where(Store.id == store_id))
        store = result.scalar_one_or_none()
        if not store:
            return {"error": f"Store {store_id} not found"}

        scheduler = LaborScheduler(self.db)
        response = await scheduler.generate_weekly_schedule(
            store=store,
            week_start=week_start,
            labor_budget_override=budget_override,
        )
        return {
            "schedules_created": response.schedules_created,
            "total_hours": response.total_hours,
            "labor_cost": response.labor_cost,
            "labor_pct_of_sales": response.labor_pct_of_sales,
            "coverage_summary": response.coverage_summary,
            "compliance_warnings": response.compliance_warnings,
        }
