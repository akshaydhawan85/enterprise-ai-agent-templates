"""Tool: Run inventory accuracy analysis."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.services.inventory_manager import InventoryManager


class AuditInventoryTool:
    """Runs an inventory accuracy audit and returns discrepancies and recommendations."""

    name = "audit_inventory"

    def __init__(self, db: AsyncSession):
        self.db = db

    def get_definition(self) -> Dict[str, Any]:
        return {
            "toolSpec": {
                "name": self.name,
                "description": (
                    "Run an inventory accuracy analysis for a store. "
                    "Computes on-hand accuracy percentage, identifies discrepancies exceeding the variance threshold, "
                    "provides department-level breakdown, and generates recommendations for improving inventory accuracy. "
                    "Uses cycle count data comparing system on-hand vs physical counts."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "store_id": {
                                "type": "string",
                                "description": "UUID of the store",
                            },
                            "department": {
                                "type": "string",
                                "description": "Optional department filter (e.g. 'Apparel', 'Electronics')",
                            },
                            "date_from": {
                                "type": "string",
                                "description": "Start date in YYYY-MM-DD format (default: 30 days ago)",
                            },
                            "date_to": {
                                "type": "string",
                                "description": "End date in YYYY-MM-DD format (default: today)",
                            },
                        },
                        "required": ["store_id"],
                    }
                },
            }
        }

    async def execute(self, tool_input: Dict[str, Any], user: Optional[CurrentUser] = None) -> Dict[str, Any]:
        store_id = uuid.UUID(tool_input["store_id"])
        department = tool_input.get("department")
        date_from = date.fromisoformat(tool_input["date_from"]) if tool_input.get("date_from") else None
        date_to = date.fromisoformat(tool_input["date_to"]) if tool_input.get("date_to") else None

        manager = InventoryManager(self.db)
        result = await manager.run_accuracy_audit(
            store_id=store_id,
            department=department,
            date_from=date_from,
            date_to=date_to,
        )
        return {
            "total_skus_counted": result.total_skus_counted,
            "on_hand_accuracy_pct": result.on_hand_accuracy_pct,
            "total_variance_units": result.total_variance_units,
            "total_variance_value": result.total_variance_value,
            "discrepancy_count": len(result.discrepancies),
            "top_discrepancies": result.discrepancies[:10],
            "department_breakdown": result.department_breakdown,
            "recommendations": result.recommendations,
        }
