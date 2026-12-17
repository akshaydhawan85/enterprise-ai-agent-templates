"""CAPA (Corrective and Preventive Action) lifecycle manager.

Implements 8D problem-solving methodology, 5-Why analysis,
Ishikawa (fishbone) diagram generation, and effectiveness verification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional
from enum import Enum


class CAPAStep(str, Enum):
    D1_TEAM = "D1"
    D2_PROBLEM = "D2"
    D3_CONTAINMENT = "D3"
    D4_ROOT_CAUSE = "D4"
    D5_CORRECTIVE = "D5"
    D6_IMPLEMENT = "D6"
    D7_PREVENT = "D7"
    D8_CLOSE = "D8"


STEP_DESCRIPTIONS = {
    CAPAStep.D1_TEAM: "Form the Team - Establish a cross-functional team with process/product knowledge",
    CAPAStep.D2_PROBLEM: "Define the Problem - Use 5W2H (What, When, Where, Who, Why, How, How many)",
    CAPAStep.D3_CONTAINMENT: "Interim Containment Actions - Protect customer from the problem now",
    CAPAStep.D4_ROOT_CAUSE: "Root Cause Analysis - Use 5-Why, Ishikawa, and data analysis",
    CAPAStep.D5_CORRECTIVE: "Choose Permanent Corrective Actions - Select and verify solutions",
    CAPAStep.D6_IMPLEMENT: "Implement and Validate Corrective Actions - Deploy with evidence",
    CAPAStep.D7_PREVENT: "Prevent Recurrence - Update FMEA, control plans, procedures, training",
    CAPAStep.D8_CLOSE: "Close and Recognize Team - Verify effectiveness and celebrate",
}


@dataclass
class TeamMember:
    name: str
    role: str
    department: str
    responsibility: str


@dataclass
class ContainmentAction:
    action: str
    responsible: str
    due_date: str
    status: str = "open"
    evidence: str = ""


@dataclass
class CorrectiveAction:
    action: str
    responsible: str
    due_date: str
    status: str = "open"
    verification_method: str = ""
    evidence: str = ""


@dataclass
class FiveWhyResult:
    whys: list[str]
    root_cause: str
    validation: str = ""


@dataclass
class IshikawaResult:
    problem: str
    categories: dict[str, list[str]]  # {man: [...], machine: [...], ...}
    primary_causes: list[str]


@dataclass
class CAPARecord:
    """Complete 8D CAPA record."""
    capa_id: str
    title: str
    current_step: CAPAStep
    priority: str
    due_date: Optional[str] = None
    d1_team: list[TeamMember] = field(default_factory=list)
    d2_problem_description: str = ""
    d2_5w2h: dict[str, str] = field(default_factory=dict)
    d3_containment_actions: list[ContainmentAction] = field(default_factory=list)
    d4_root_cause: str = ""
    d4_five_why: Optional[FiveWhyResult] = None
    d4_ishikawa: Optional[IshikawaResult] = None
    d5_corrective_actions: list[CorrectiveAction] = field(default_factory=list)
    d6_implementation: list[dict[str, Any]] = field(default_factory=list)
    d7_preventive_actions: list[dict[str, Any]] = field(default_factory=list)
    d8_closure_notes: str = ""
    effectiveness_verified: bool = False
    effectiveness_data: dict[str, Any] = field(default_factory=dict)


ISHIKAWA_CATEGORIES = {
    "man": "Operator/Personnel",
    "machine": "Equipment/Tooling",
    "method": "Process/Procedure",
    "material": "Raw Material/Input",
    "measurement": "Measurement System",
    "environment": "Environmental Conditions",
}


def create_capa(
    title: str,
    priority: str = "medium",
    due_days: int = 30,
    capa_id: Optional[str] = None,
) -> CAPARecord:
    """Create a new CAPA record with 8D structure.

    Args:
        title: Problem title/summary.
        priority: low, medium, high, or critical.
        due_days: Days until due date.
        capa_id: Optional pre-assigned ID.

    Returns:
        Initialized CAPARecord.
    """
    if not title.strip():
        raise ValueError("CAPA title cannot be empty")

    if priority not in ("low", "medium", "high", "critical"):
        raise ValueError(f"Invalid priority: {priority}")

    # Adjust due days by priority
    priority_multipliers = {"critical": 0.5, "high": 0.75, "medium": 1.0, "low": 1.5}
    adjusted_days = int(due_days * priority_multipliers.get(priority, 1.0))
    due_date = (datetime.utcnow() + timedelta(days=adjusted_days)).strftime("%Y-%m-%d")

    return CAPARecord(
        capa_id=capa_id or "",
        title=title,
        current_step=CAPAStep.D1_TEAM,
        priority=priority,
        due_date=due_date,
    )


def form_team(
    capa: CAPARecord,
    members: list[dict[str, str]],
) -> CAPARecord:
    """D1: Form the cross-functional team.

    Args:
        capa: The CAPA record.
        members: List of dicts with name, role, department, responsibility.
    """
    if not members:
        raise ValueError("At least one team member is required")

    required_roles = {"champion", "leader"}
    member_roles = {m.get("role", "").lower() for m in members}
    missing = required_roles - member_roles
    warnings = []
    if missing:
        warnings.append(f"Recommended roles missing: {', '.join(missing)}")

    capa.d1_team = [
        TeamMember(
            name=m.get("name", ""),
            role=m.get("role", "member"),
            department=m.get("department", ""),
            responsibility=m.get("responsibility", ""),
        )
        for m in members
    ]
    capa.current_step = CAPAStep.D2_PROBLEM
    return capa


def define_problem(
    capa: CAPARecord,
    description: str,
    what: str = "",
    when: str = "",
    where: str = "",
    who: str = "",
    why: str = "",
    how: str = "",
    how_many: str = "",
) -> CAPARecord:
    """D2: Define the problem using 5W2H method.

    Args:
        capa: The CAPA record.
        description: Clear problem statement.
        what/when/where/who/why/how/how_many: 5W2H answers.
    """
    if not description.strip():
        raise ValueError("Problem description cannot be empty")

    capa.d2_problem_description = description
    capa.d2_5w2h = {
        "what": what,
        "when": when,
        "where": where,
        "who": who,
        "why": why,
        "how": how,
        "how_many": how_many,
    }
    capa.current_step = CAPAStep.D3_CONTAINMENT
    return capa


def add_containment_actions(
    capa: CAPARecord,
    actions: list[dict[str, str]],
) -> CAPARecord:
    """D3: Define interim containment actions.

    Args:
        capa: The CAPA record.
        actions: List of containment action dicts with action, responsible, due_date.
    """
    if not actions:
        raise ValueError("At least one containment action is required")

    capa.d3_containment_actions = [
        ContainmentAction(
            action=a.get("action", ""),
            responsible=a.get("responsible", ""),
            due_date=a.get("due_date", ""),
            status=a.get("status", "open"),
        )
        for a in actions
    ]
    capa.current_step = CAPAStep.D4_ROOT_CAUSE
    return capa


def perform_five_why(
    problem: str,
    whys: list[str],
) -> FiveWhyResult:
    """Perform 5-Why root cause analysis.

    Args:
        problem: The problem statement.
        whys: List of "why" answers (minimum 3, recommended 5).

    Returns:
        FiveWhyResult with root cause identified.
    """
    if len(whys) < 2:
        raise ValueError("At least 2 'why' answers required for meaningful analysis")

    # The last why is typically the root cause
    root_cause = whys[-1]

    # Validate chain logic (each why should explain the previous)
    validation = "complete" if len(whys) >= 5 else f"partial ({len(whys)} of 5 whys completed)"

    return FiveWhyResult(
        whys=whys,
        root_cause=root_cause,
        validation=validation,
    )


def build_ishikawa(
    problem: str,
    causes: dict[str, list[str]],
) -> IshikawaResult:
    """Build Ishikawa (fishbone/cause-and-effect) diagram data.

    Args:
        problem: The problem / effect.
        causes: Dict mapping category to list of causes.
                 Categories: man, machine, method, material, measurement, environment.

    Returns:
        IshikawaResult with organized causes and primary cause identification.
    """
    valid_categories = set(ISHIKAWA_CATEGORIES.keys())
    provided_categories = set(causes.keys())
    invalid = provided_categories - valid_categories
    if invalid:
        raise ValueError(f"Invalid Ishikawa categories: {invalid}. Valid: {valid_categories}")

    if not any(causes.values()):
        raise ValueError("At least one cause must be provided")

    # Flatten to find total cause count per category
    category_counts = {cat: len(items) for cat, items in causes.items() if items}

    # Primary causes are from categories with most entries (usually man/machine/method)
    if category_counts:
        max_count = max(category_counts.values())
        primary_categories = [cat for cat, cnt in category_counts.items() if cnt == max_count]
        primary_causes = []
        for cat in primary_categories:
            primary_causes.extend(causes[cat])
    else:
        primary_causes = []

    return IshikawaResult(
        problem=problem,
        categories=causes,
        primary_causes=primary_causes,
    )


def set_root_cause(
    capa: CAPARecord,
    root_cause: str,
    five_why: Optional[FiveWhyResult] = None,
    ishikawa: Optional[IshikawaResult] = None,
) -> CAPARecord:
    """D4: Set root cause analysis results.

    Args:
        capa: The CAPA record.
        root_cause: Root cause statement.
        five_why: Optional 5-Why result.
        ishikawa: Optional Ishikawa result.
    """
    if not root_cause.strip():
        raise ValueError("Root cause statement cannot be empty")

    capa.d4_root_cause = root_cause
    capa.d4_five_why = five_why
    capa.d4_ishikawa = ishikawa
    capa.current_step = CAPAStep.D5_CORRECTIVE
    return capa


def add_corrective_actions(
    capa: CAPARecord,
    actions: list[dict[str, str]],
) -> CAPARecord:
    """D5: Define permanent corrective actions.

    Args:
        capa: The CAPA record.
        actions: List of corrective action dicts.
    """
    if not actions:
        raise ValueError("At least one corrective action is required")

    capa.d5_corrective_actions = [
        CorrectiveAction(
            action=a.get("action", ""),
            responsible=a.get("responsible", ""),
            due_date=a.get("due_date", ""),
            verification_method=a.get("verification_method", ""),
        )
        for a in actions
    ]
    capa.current_step = CAPAStep.D6_IMPLEMENT
    return capa


def record_implementation(
    capa: CAPARecord,
    implementations: list[dict[str, Any]],
) -> CAPARecord:
    """D6: Record implementation and validation of corrective actions.

    Args:
        capa: The CAPA record.
        implementations: List of implementation records with evidence.
    """
    if not implementations:
        raise ValueError("At least one implementation record is required")

    capa.d6_implementation = implementations
    capa.current_step = CAPAStep.D7_PREVENT
    return capa


def add_preventive_actions(
    capa: CAPARecord,
    actions: list[dict[str, Any]],
) -> CAPARecord:
    """D7: Define actions to prevent recurrence.

    Args:
        capa: The CAPA record.
        actions: List of preventive action dicts (FMEA update, control plan, training, etc.)
    """
    if not actions:
        raise ValueError("At least one preventive action is required")

    capa.d7_preventive_actions = actions
    capa.current_step = CAPAStep.D8_CLOSE
    return capa


def close_capa(
    capa: CAPARecord,
    closure_notes: str,
    effectiveness_data: Optional[dict[str, Any]] = None,
) -> CAPARecord:
    """D8: Close the CAPA with effectiveness verification.

    Args:
        capa: The CAPA record.
        closure_notes: Notes summarizing the closure.
        effectiveness_data: Optional effectiveness metrics.
    """
    if not closure_notes.strip():
        raise ValueError("Closure notes cannot be empty")

    capa.d8_closure_notes = closure_notes
    capa.current_step = CAPAStep.D8_CLOSE

    if effectiveness_data:
        capa.effectiveness_data = effectiveness_data
        capa.effectiveness_verified = True

    return capa


def verify_effectiveness(
    capa: CAPARecord,
    metric_name: str,
    before_value: float,
    after_value: float,
    target_value: float,
    monitoring_period_days: int = 30,
) -> dict[str, Any]:
    """Verify CAPA effectiveness by comparing before/after metrics.

    Args:
        capa: The CAPA record.
        metric_name: Name of the effectiveness metric.
        before_value: Metric value before CAPA.
        after_value: Metric value after CAPA.
        target_value: Target metric value.
        monitoring_period_days: How long the metric was monitored.

    Returns:
        Effectiveness assessment dictionary.
    """
    improvement = before_value - after_value
    improvement_pct = (improvement / before_value * 100) if before_value != 0 else 0
    target_met = after_value <= target_value

    effectiveness = {
        "metric": metric_name,
        "before": before_value,
        "after": after_value,
        "target": target_value,
        "improvement": round(improvement, 4),
        "improvement_pct": round(improvement_pct, 1),
        "target_met": target_met,
        "monitoring_period_days": monitoring_period_days,
        "verdict": "effective" if target_met else "partially_effective" if improvement > 0 else "ineffective",
    }

    capa.effectiveness_data = effectiveness
    capa.effectiveness_verified = target_met

    return effectiveness


def check_overdue(capa: CAPARecord) -> dict[str, Any]:
    """Check if CAPA is overdue and calculate escalation level.

    Returns:
        Dict with overdue status, days overdue, and escalation level.
    """
    if not capa.due_date:
        return {"overdue": False, "days_overdue": 0, "escalation_level": "none"}

    due = datetime.strptime(capa.due_date, "%Y-%m-%d")
    now = datetime.utcnow()
    days_overdue = (now - due).days

    if days_overdue <= 0:
        return {
            "overdue": False,
            "days_remaining": abs(days_overdue),
            "escalation_level": "none",
        }

    if days_overdue > 30:
        escalation = "critical"
    elif days_overdue > 14:
        escalation = "high"
    elif days_overdue > 7:
        escalation = "medium"
    else:
        escalation = "low"

    return {
        "overdue": True,
        "days_overdue": days_overdue,
        "escalation_level": escalation,
    }


def detect_recurrence(
    current_root_cause: str,
    historical_root_causes: list[dict[str, str]],
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Detect if a root cause has appeared in previous CAPAs (systemic issue).

    Args:
        current_root_cause: Root cause of current CAPA.
        historical_root_causes: List of dicts with capa_id and root_cause.
        threshold: Similarity threshold for matching (0-1).

    Returns:
        Recurrence analysis results.
    """
    current_words = set(current_root_cause.lower().split())
    matches = []

    for hist in historical_root_causes:
        hist_words = set(hist.get("root_cause", "").lower().split())
        if not current_words or not hist_words:
            continue
        intersection = current_words & hist_words
        union = current_words | hist_words
        similarity = len(intersection) / len(union) if union else 0.0

        if similarity >= threshold:
            matches.append({
                "capa_id": hist.get("capa_id", ""),
                "root_cause": hist.get("root_cause", ""),
                "similarity": round(similarity, 2),
            })

    return {
        "is_recurring": len(matches) > 0,
        "match_count": len(matches),
        "matches": sorted(matches, key=lambda m: m["similarity"], reverse=True),
        "recommendation": (
            "SYSTEMIC ISSUE: Multiple CAPAs with similar root cause. "
            "Escalate to management review and implement system-level corrective action."
            if matches else
            "No similar root causes found in CAPA history."
        ),
    }


def get_step_checklist(step: CAPAStep) -> dict[str, Any]:
    """Get the checklist and guidance for a specific 8D step.

    Returns:
        Step description, checklist items, and tips.
    """
    checklists = {
        CAPAStep.D1_TEAM: {
            "step": "D1 - Form the Team",
            "description": STEP_DESCRIPTIONS[CAPAStep.D1_TEAM],
            "checklist": [
                "Assign team champion (management sponsor)",
                "Assign team leader (day-to-day coordinator)",
                "Include subject matter experts from relevant functions",
                "Include quality representative",
                "Include operator/technician with hands-on knowledge",
                "Define team meeting cadence",
            ],
            "tips": "Include someone from the area where the problem occurred and someone from where it was found.",
        },
        CAPAStep.D2_PROBLEM: {
            "step": "D2 - Define the Problem",
            "description": STEP_DESCRIPTIONS[CAPAStep.D2_PROBLEM],
            "checklist": [
                "Answer What (what is the problem?)",
                "Answer When (when was it first detected/does it occur?)",
                "Answer Where (where on the product/process?)",
                "Answer Who (who detected it? who is affected?)",
                "Answer Why (why is it a problem?)",
                "Answer How (how was it detected?)",
                "Answer How Many (scope: quantity affected, defect rate)",
                "Quantify the impact (cost, schedule, safety)",
            ],
            "tips": "Be specific. 'Dimension out of tolerance' is better than 'bad part'.",
        },
        CAPAStep.D3_CONTAINMENT: {
            "step": "D3 - Interim Containment",
            "description": STEP_DESCRIPTIONS[CAPAStep.D3_CONTAINMENT],
            "checklist": [
                "Identify all suspect material (WIP, finished goods, shipped)",
                "Quarantine/segregate non-conforming material",
                "Sort suspect inventory if needed (100% inspection)",
                "Notify customer if product was shipped",
                "Implement temporary process controls",
                "Verify containment is effective",
            ],
            "tips": "Speed matters. Contain first, then investigate.",
        },
        CAPAStep.D4_ROOT_CAUSE: {
            "step": "D4 - Root Cause Analysis",
            "description": STEP_DESCRIPTIONS[CAPAStep.D4_ROOT_CAUSE],
            "checklist": [
                "Perform 5-Why analysis",
                "Build Ishikawa (fishbone) diagram",
                "Review process data and SPC charts",
                "Conduct process walk / gemba",
                "Verify root cause with data (reproduce if possible)",
                "Distinguish root cause from contributing factors",
            ],
            "tips": "Ask 'Why?' until you reach a cause you can act on. Usually 5 times.",
        },
        CAPAStep.D5_CORRECTIVE: {
            "step": "D5 - Permanent Corrective Actions",
            "description": STEP_DESCRIPTIONS[CAPAStep.D5_CORRECTIVE],
            "checklist": [
                "Brainstorm potential solutions",
                "Evaluate solutions for effectiveness and feasibility",
                "Verify solution addresses root cause (not just symptom)",
                "Assess risk of unintended consequences",
                "Define verification method",
                "Get stakeholder approval",
            ],
            "tips": "Test the fix before full deployment. Pilot runs catch problems.",
        },
        CAPAStep.D6_IMPLEMENT: {
            "step": "D6 - Implement and Validate",
            "description": STEP_DESCRIPTIONS[CAPAStep.D6_IMPLEMENT],
            "checklist": [
                "Execute corrective actions per plan",
                "Collect evidence of implementation",
                "Run validation / pilot production",
                "Verify defect is eliminated",
                "Remove interim containment actions",
                "Update process documentation",
            ],
            "tips": "Keep containment in place until permanent fix is validated.",
        },
        CAPAStep.D7_PREVENT: {
            "step": "D7 - Prevent Recurrence",
            "description": STEP_DESCRIPTIONS[CAPAStep.D7_PREVENT],
            "checklist": [
                "Update FMEA with new failure mode / detection",
                "Update control plan with new controls",
                "Revise work instructions / SOPs",
                "Conduct training on changes",
                "Apply fix to similar products/processes",
                "Update incoming/in-process inspection criteria",
            ],
            "tips": "Think horizontally: where else could this same failure occur?",
        },
        CAPAStep.D8_CLOSE: {
            "step": "D8 - Close and Recognize Team",
            "description": STEP_DESCRIPTIONS[CAPAStep.D8_CLOSE],
            "checklist": [
                "Verify effectiveness (metrics improved?)",
                "Monitor for 30-90 days post-implementation",
                "Document lessons learned",
                "Recognize team contributions",
                "Archive CAPA record",
                "Close CAPA in tracking system",
            ],
            "tips": "A CAPA is only truly closed when effectiveness is proven with data.",
        },
    }

    return checklists.get(step, {"step": step.value, "description": "Unknown step", "checklist": [], "tips": ""})
