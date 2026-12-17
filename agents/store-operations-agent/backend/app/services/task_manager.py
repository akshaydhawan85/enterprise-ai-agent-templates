"""Store task generation, prioritization, and completion tracking."""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Employee,
    InventoryCount,
    Role,
    ShrinkageEvent,
    Store,
    Task,
    TaskCategory,
    TaskPriority,
    TaskStatus,
)
from app.schemas import TaskCreate

logger = logging.getLogger(__name__)

# Daily recurring task templates
DAILY_OPENING_TASKS = [
    {"title": "Opening cash count and register verification", "category": TaskCategory.OPENING, "priority": TaskPriority.HIGH, "compliance_required": True},
    {"title": "Check store lighting and signage", "category": TaskCategory.OPENING, "priority": TaskPriority.MEDIUM, "compliance_required": False},
    {"title": "Review and activate daily promotions", "category": TaskCategory.OPENING, "priority": TaskPriority.HIGH, "compliance_required": False},
    {"title": "Walk the sales floor - check displays and zones", "category": TaskCategory.OPENING, "priority": TaskPriority.MEDIUM, "compliance_required": False},
    {"title": "Review overnight online orders for BOPIS fulfillment", "category": TaskCategory.OPENING, "priority": TaskPriority.HIGH, "compliance_required": False},
]

DAILY_CLOSING_TASKS = [
    {"title": "Closing cash reconciliation and safe drop", "category": TaskCategory.CLOSING, "priority": TaskPriority.CRITICAL, "compliance_required": True},
    {"title": "Run end-of-day sales report", "category": TaskCategory.CLOSING, "priority": TaskPriority.MEDIUM, "compliance_required": False},
    {"title": "Lock all entrances and set security alarm", "category": TaskCategory.CLOSING, "priority": TaskPriority.CRITICAL, "compliance_required": True},
    {"title": "Clean fitting rooms and return merchandise to floor", "category": TaskCategory.CLOSING, "priority": TaskPriority.MEDIUM, "compliance_required": False},
    {"title": "Restock high-traffic areas for next day", "category": TaskCategory.CLOSING, "priority": TaskPriority.MEDIUM, "compliance_required": False},
]

DAILY_OPERATIONS_TASKS = [
    {"title": "Process incoming shipments and verify receiving accuracy", "category": TaskCategory.OPERATIONS, "priority": TaskPriority.HIGH, "compliance_required": False},
    {"title": "Process customer returns and damages", "category": TaskCategory.OPERATIONS, "priority": TaskPriority.MEDIUM, "compliance_required": False},
    {"title": "Check and restock register supplies", "category": TaskCategory.OPERATIONS, "priority": TaskPriority.LOW, "compliance_required": False},
]

WEEKLY_TASKS = [
    {"title": "Weekly safety walk and hazard inspection", "category": TaskCategory.SAFETY, "priority": TaskPriority.HIGH, "compliance_required": True},
    {"title": "Review weekly labor vs budget and adjust next week schedule", "category": TaskCategory.OPERATIONS, "priority": TaskPriority.HIGH, "compliance_required": False},
    {"title": "Update visual merchandising per planogram directives", "category": TaskCategory.MERCHANDISING, "priority": TaskPriority.MEDIUM, "compliance_required": False, "requires_photo": True},
    {"title": "Review shrinkage events and loss prevention actions", "category": TaskCategory.COMPLIANCE, "priority": TaskPriority.HIGH, "compliance_required": True},
    {"title": "Conduct cycle counts for scheduled items", "category": TaskCategory.OPERATIONS, "priority": TaskPriority.HIGH, "compliance_required": True},
]


class TaskManager:
    """Generates, prioritizes, and manages store operational tasks."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_daily_tasks(self, store_id: uuid.UUID, target_date: date) -> List[Task]:
        """Auto-generate daily tasks for a store based on templates and triggers."""
        tasks: List[Task] = []

        # Check for existing tasks to avoid duplicates
        existing = await self.db.execute(
            select(Task.title)
            .where(Task.store_id == store_id, Task.due_date == target_date)
        )
        existing_titles = {r[0] for r in existing.all()}

        # Generate opening tasks
        for template in DAILY_OPENING_TASKS:
            if template["title"] not in existing_titles:
                task = self._create_task_from_template(store_id, template, target_date)
                tasks.append(task)

        # Generate closing tasks
        for template in DAILY_CLOSING_TASKS:
            if template["title"] not in existing_titles:
                task = self._create_task_from_template(store_id, template, target_date)
                tasks.append(task)

        # Generate operations tasks
        for template in DAILY_OPERATIONS_TASKS:
            if template["title"] not in existing_titles:
                task = self._create_task_from_template(store_id, template, target_date)
                tasks.append(task)

        # Weekly tasks (Monday only)
        if target_date.weekday() == 0:
            for template in WEEKLY_TASKS:
                if template["title"] not in existing_titles:
                    task = self._create_task_from_template(store_id, template, target_date)
                    tasks.append(task)

        # Event-triggered tasks
        triggered = await self._generate_triggered_tasks(store_id, target_date, existing_titles)
        tasks.extend(triggered)

        # Auto-assign tasks to available employees
        tasks = await self._auto_assign_tasks(store_id, tasks, target_date)

        for task in tasks:
            self.db.add(task)
        await self.db.flush()

        return tasks

    def compute_priority_score(self, task_data: TaskCreate) -> Dict[str, float]:
        """Compute urgency and impact scores for task prioritization.

        Priority Score = urgency * impact * compliance_multiplier
        - urgency: based on due date proximity and priority level
        - impact: estimated effect on sales/operations
        - compliance_multiplier: 1.5x for compliance-required tasks
        """
        urgency = self._compute_urgency(task_data.priority, task_data.due_date)
        impact = self._compute_impact(task_data.category, task_data.priority)
        return {"urgency": round(urgency, 3), "impact": round(impact, 3)}

    async def get_task_completion_stats(self, store_id: uuid.UUID, date_from: date, date_to: date) -> Dict[str, Any]:
        """Get task completion statistics for a store over a date range."""
        result = await self.db.execute(
            select(
                Task.status,
                func.count(Task.id).label("count"),
            )
            .where(
                Task.store_id == store_id,
                Task.due_date >= date_from,
                Task.due_date <= date_to,
            )
            .group_by(Task.status)
        )
        rows = result.all()
        stats = {r[0].value: r[1] for r in rows}
        total = sum(stats.values())
        completed = stats.get("completed", 0)

        # By category
        cat_result = await self.db.execute(
            select(
                Task.category,
                Task.status,
                func.count(Task.id),
            )
            .where(
                Task.store_id == store_id,
                Task.due_date >= date_from,
                Task.due_date <= date_to,
            )
            .group_by(Task.category, Task.status)
        )
        cat_rows = cat_result.all()
        by_category: Dict[str, Dict[str, int]] = {}
        for cat, status, count in cat_rows:
            cat_key = cat.value
            if cat_key not in by_category:
                by_category[cat_key] = {}
            by_category[cat_key][status.value] = count

        return {
            "total_tasks": total,
            "completed": completed,
            "completion_rate": round((completed / total * 100) if total > 0 else 0, 1),
            "by_status": stats,
            "by_category": by_category,
            "overdue": stats.get("overdue", 0),
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _create_task_from_template(self, store_id: uuid.UUID, template: Dict[str, Any], target_date: date) -> Task:
        priority = template["priority"]
        category = template["category"]
        urgency = self._compute_urgency(priority, target_date)
        impact = self._compute_impact(category, priority)

        return Task(
            store_id=store_id,
            title=template["title"],
            description=f"Auto-generated {category.value} task: {template['title']}",
            category=category,
            priority=priority,
            status=TaskStatus.PENDING,
            due_date=target_date,
            is_recurring=True,
            recurrence_pattern="daily" if template not in WEEKLY_TASKS else "weekly",
            requires_photo=template.get("requires_photo", False),
            compliance_required=template.get("compliance_required", False),
            urgency_score=urgency,
            impact_score=impact,
        )

    async def _generate_triggered_tasks(
        self, store_id: uuid.UUID, target_date: date, existing_titles: set
    ) -> List[Task]:
        """Generate tasks triggered by recent events."""
        tasks: List[Task] = []

        # Trigger: Recent high-variance inventory counts -> investigate discrepancy task
        recent_variances = await self.db.execute(
            select(InventoryCount)
            .where(
                InventoryCount.store_id == store_id,
                InventoryCount.count_date >= target_date - __import__("datetime").timedelta(days=3),
                InventoryCount.variance_pct > 5.0,
            )
            .limit(5)
        )
        for count in recent_variances.scalars().all():
            title = f"Investigate inventory discrepancy for count {str(count.id)[:8]}"
            if title not in existing_titles:
                tasks.append(Task(
                    store_id=store_id,
                    title=title,
                    description=f"Inventory count shows {count.variance_pct:.1f}% variance ({count.variance} units). Investigate root cause.",
                    category=TaskCategory.OPERATIONS,
                    priority=TaskPriority.HIGH,
                    status=TaskStatus.PENDING,
                    due_date=target_date,
                    urgency_score=0.85,
                    impact_score=0.80,
                    compliance_required=False,
                ))

        # Trigger: Recent unresolved shrinkage events -> follow-up task
        unresolved_shrinkage = await self.db.execute(
            select(func.count(ShrinkageEvent.id))
            .where(
                ShrinkageEvent.store_id == store_id,
                ShrinkageEvent.is_resolved == False,
            )
        )
        unresolved_count = unresolved_shrinkage.scalar() or 0
        if unresolved_count > 0:
            title = f"Review {unresolved_count} unresolved shrinkage events"
            if title not in existing_titles:
                tasks.append(Task(
                    store_id=store_id,
                    title=title,
                    description=f"There are {unresolved_count} unresolved shrinkage events requiring management review and resolution.",
                    category=TaskCategory.COMPLIANCE,
                    priority=TaskPriority.HIGH if unresolved_count > 5 else TaskPriority.MEDIUM,
                    status=TaskStatus.PENDING,
                    due_date=target_date,
                    urgency_score=0.80,
                    impact_score=0.75,
                    compliance_required=True,
                ))

        return tasks

    async def _auto_assign_tasks(self, store_id: uuid.UUID, tasks: List[Task], target_date: date) -> List[Task]:
        """Auto-assign tasks to available employees based on role and department."""
        employees_result = await self.db.execute(
            select(Employee)
            .where(Employee.store_id == store_id, Employee.is_active == True)
            .order_by(Employee.role)
        )
        employees = list(employees_result.scalars().all())
        if not employees:
            return tasks

        managers = [e for e in employees if e.role in (Role.STORE_MANAGER, Role.ASSISTANT_MANAGER)]
        associates = [e for e in employees if e.role == Role.ASSOCIATE]

        # Track assignment count per employee for even distribution
        assignment_counts: Dict[uuid.UUID, int] = {e.id: 0 for e in employees}

        for task in tasks:
            # Compliance and critical tasks go to managers
            if task.compliance_required or task.priority == TaskPriority.CRITICAL:
                pool = managers if managers else employees
            else:
                pool = associates if associates else employees

            if pool:
                # Pick employee with fewest assignments
                assignee = min(pool, key=lambda e: assignment_counts[e.id])
                task.assigned_to = assignee.id
                assignment_counts[assignee.id] += 1

        return tasks

    def _compute_urgency(self, priority: TaskPriority, due_date: date) -> float:
        """Compute urgency score (0.0-1.0) based on priority and due date proximity."""
        priority_base = {
            TaskPriority.CRITICAL: 0.95,
            TaskPriority.HIGH: 0.75,
            TaskPriority.MEDIUM: 0.50,
            TaskPriority.LOW: 0.25,
        }
        base = priority_base.get(priority, 0.50)

        days_until_due = (due_date - date.today()).days
        if days_until_due <= 0:
            time_factor = 1.0  # overdue
        elif days_until_due <= 1:
            time_factor = 0.9
        elif days_until_due <= 3:
            time_factor = 0.7
        elif days_until_due <= 7:
            time_factor = 0.5
        else:
            time_factor = 0.3

        return min(1.0, base * 0.6 + time_factor * 0.4)

    def _compute_impact(self, category: TaskCategory, priority: TaskPriority) -> float:
        """Compute impact score (0.0-1.0) based on category's effect on operations."""
        category_impact = {
            TaskCategory.OPENING: 0.80,
            TaskCategory.CLOSING: 0.80,
            TaskCategory.MERCHANDISING: 0.70,
            TaskCategory.OPERATIONS: 0.65,
            TaskCategory.SAFETY: 0.90,
            TaskCategory.COMPLIANCE: 0.85,
        }
        base = category_impact.get(category, 0.50)
        priority_mult = {
            TaskPriority.CRITICAL: 1.0,
            TaskPriority.HIGH: 0.85,
            TaskPriority.MEDIUM: 0.65,
            TaskPriority.LOW: 0.45,
        }
        return min(1.0, base * priority_mult.get(priority, 0.65))
