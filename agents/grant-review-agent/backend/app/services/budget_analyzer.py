"""Budget analysis service implementing federal cost principles.

Analyzes proposed budgets against 2 CFR 200 Subpart E cost principles,
SF-424A categories, allowability rules, cost sharing/matching requirements,
indirect cost rates, and reasonableness benchmarks.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..config import settings

logger = logging.getLogger(__name__)


# Unallowable costs per 2 CFR 200.420-475
UNALLOWABLE_KEYWORDS = [
    "entertainment",
    "alcohol",
    "alcoholic",
    "lobbying",
    "fines",
    "penalties",
    "bad debt",
    "bad debts",
    "contingency",
    "contributions",
    "donations",
    "fundraising",
    "goods for personal use",
    "housing",
    "interest",
    "memberships (social)",
    "selling and marketing",
]

# Costs requiring prior approval per 2 CFR 200
PRIOR_APPROVAL_KEYWORDS = [
    "foreign travel",
    "international travel",
    "equipment",
    "pre-award",
    "participant support",
    "capital expenditure",
    "rearrangement",
    "reconversion",
    "subaward over 25000",
]

SALARY_CAP_PROGRAMS = {
    "nih": 221_900.00,
    "nsf": None,  # No cap but reasonableness applies
}


@dataclass
class BudgetLineAnalysis:
    """Analysis of a single budget line item."""
    category: str
    description: str
    federal_amount: float
    non_federal_amount: float
    total_amount: float
    is_allowable: bool
    allowability_notes: str
    requires_prior_approval: bool
    reasonableness_flag: Optional[str] = None


@dataclass
class IndirectCostAnalysis:
    """Analysis of indirect cost rate and base."""
    rate_type: str  # negotiated, de_minimis, none
    rate: float
    base_amount: float
    indirect_amount: float
    is_within_limits: bool
    notes: str


@dataclass
class MatchAnalysis:
    """Analysis of cost sharing / matching requirements."""
    required: bool
    required_ratio: Optional[float]
    federal_share: float
    non_federal_share: float
    total_project: float
    actual_ratio: float
    meets_requirement: bool
    cash_match: float
    in_kind_match: float
    notes: str


@dataclass
class BudgetAnalysisReport:
    """Complete budget analysis report."""
    application_id: str
    total_federal: float
    total_non_federal: float
    total_budget: float
    category_breakdown: Dict[str, float]
    line_analyses: List[BudgetLineAnalysis] = field(default_factory=list)
    unallowable_costs: List[Dict[str, Any]] = field(default_factory=list)
    prior_approval_needed: List[Dict[str, Any]] = field(default_factory=list)
    indirect_cost_analysis: Optional[IndirectCostAnalysis] = None
    match_analysis: Optional[MatchAnalysis] = None
    reasonableness_flags: List[Dict[str, Any]] = field(default_factory=list)
    overall_assessment: str = ""


class BudgetAnalyzer:
    """Analyzes grant budgets for compliance with federal cost principles."""

    def __init__(
        self,
        salary_cap: Optional[float] = None,
        program_type: Optional[str] = None,
    ) -> None:
        self.salary_cap = salary_cap
        self.program_type = program_type
        if program_type and program_type.lower() in SALARY_CAP_PROGRAMS:
            self.salary_cap = SALARY_CAP_PROGRAMS[program_type.lower()] or self.salary_cap

    def check_allowability(
        self, description: str, category: str
    ) -> tuple[bool, str]:
        """Check if a cost is allowable per 2 CFR 200 Subpart E.

        A cost is allowable if it is: necessary, reasonable, allocable,
        and consistently treated. Certain categories are explicitly
        unallowable (2 CFR 200.420-475).
        """
        desc_lower = description.lower()
        for keyword in UNALLOWABLE_KEYWORDS:
            if keyword in desc_lower:
                return False, f"Unallowable cost per 2 CFR 200: '{keyword}' identified in description."
        return True, "Cost appears allowable. Subject to further review for necessity, reasonableness, and allocability."

    def check_prior_approval(
        self, description: str, category: str, amount: float
    ) -> tuple[bool, str]:
        """Determine if a cost requires prior approval from the federal agency."""
        desc_lower = description.lower()
        for keyword in PRIOR_APPROVAL_KEYWORDS:
            if keyword in desc_lower:
                return True, f"Prior approval required per 2 CFR 200: '{keyword}' in description."
        if category == "equipment" and amount >= settings.equipment_threshold:
            return True, f"Equipment costing ${amount:,.2f} (>=${settings.equipment_threshold:,.2f}) requires prior approval."
        return False, ""

    def check_salary_reasonableness(
        self, salary: float, role: str, fte: float = 1.0
    ) -> Optional[Dict[str, Any]]:
        """Check if salary is reasonable, applying any program-specific caps."""
        annualized = salary / fte if fte > 0 else salary
        if self.salary_cap and annualized > self.salary_cap:
            return {
                "type": "salary_cap_exceeded",
                "role": role,
                "proposed_salary": salary,
                "annualized": round(annualized, 2),
                "cap": self.salary_cap,
                "overage": round(annualized - self.salary_cap, 2),
                "note": f"Salary for '{role}' exceeds program cap of ${self.salary_cap:,.2f}.",
            }
        return None

    def analyze_line_item(
        self, item: Dict[str, Any]
    ) -> BudgetLineAnalysis:
        """Analyze a single budget line item."""
        category = item.get("category", "")
        description = item.get("description", "")
        federal_amount = item.get("federal_amount", 0)
        non_federal_amount = item.get("non_federal_amount", 0)
        total = federal_amount + non_federal_amount

        is_allowable, allowability_notes = self.check_allowability(description, category)
        requires_approval, approval_note = self.check_prior_approval(description, category, federal_amount)
        if requires_approval and approval_note:
            allowability_notes += f" {approval_note}"

        reasonableness_flag = None
        if category == "personnel":
            salary = item.get("unit_cost", federal_amount)
            fte = item.get("quantity", 1.0)
            flag = self.check_salary_reasonableness(salary, description, fte)
            if flag:
                reasonableness_flag = flag.get("note")

        return BudgetLineAnalysis(
            category=category,
            description=description,
            federal_amount=federal_amount,
            non_federal_amount=non_federal_amount,
            total_amount=total,
            is_allowable=is_allowable,
            allowability_notes=allowability_notes,
            requires_prior_approval=requires_approval,
            reasonableness_flag=reasonableness_flag,
        )

    def analyze_indirect_costs(
        self,
        budget_items: List[Dict[str, Any]],
        negotiated_rate: Optional[float] = None,
    ) -> IndirectCostAnalysis:
        """Analyze indirect (F&A) cost rate."""
        indirect_items = [i for i in budget_items if i.get("category") == "indirect"]
        direct_items = [i for i in budget_items if i.get("category") != "indirect"]

        total_direct = sum(i.get("federal_amount", 0) for i in direct_items)
        total_indirect = sum(i.get("federal_amount", 0) for i in indirect_items)

        if total_indirect == 0:
            return IndirectCostAnalysis(
                rate_type="none",
                rate=0,
                base_amount=total_direct,
                indirect_amount=0,
                is_within_limits=True,
                notes="No indirect costs claimed.",
            )

        actual_rate = total_indirect / total_direct if total_direct > 0 else 0

        if negotiated_rate is not None:
            is_within = actual_rate <= negotiated_rate + 0.001
            rate_type = "negotiated"
            notes = (
                f"Indirect rate {actual_rate:.1%} vs negotiated rate {negotiated_rate:.1%}. "
                + ("Within limits." if is_within else "EXCEEDS negotiated rate.")
            )
        else:
            de_minimis = settings.de_minimis_indirect_rate
            is_within = actual_rate <= de_minimis + 0.001
            rate_type = "de_minimis"
            notes = (
                f"No negotiated rate. Using de minimis rate of {de_minimis:.0%}. "
                f"Actual rate: {actual_rate:.1%}. "
                + ("Within de minimis limit." if is_within else "EXCEEDS de minimis rate.")
            )

        return IndirectCostAnalysis(
            rate_type=rate_type,
            rate=round(actual_rate, 4),
            base_amount=total_direct,
            indirect_amount=total_indirect,
            is_within_limits=is_within,
            notes=notes,
        )

    def analyze_match(
        self,
        budget_items: List[Dict[str, Any]],
        cost_sharing_required: bool,
        required_ratio: Optional[float],
        cash_match: float = 0,
        in_kind_match: float = 0,
    ) -> MatchAnalysis:
        """Analyze cost sharing / matching requirements."""
        federal_share = sum(i.get("federal_amount", 0) for i in budget_items)
        non_federal_share = sum(i.get("non_federal_amount", 0) for i in budget_items)
        if cash_match == 0 and in_kind_match == 0:
            cash_match = non_federal_share
        total = federal_share + non_federal_share
        actual_ratio = non_federal_share / total if total > 0 else 0

        if not cost_sharing_required:
            return MatchAnalysis(
                required=False,
                required_ratio=None,
                federal_share=federal_share,
                non_federal_share=non_federal_share,
                total_project=total,
                actual_ratio=round(actual_ratio, 4),
                meets_requirement=True,
                cash_match=cash_match,
                in_kind_match=in_kind_match,
                notes="Cost sharing not required for this program.",
            )

        meets = True
        notes = ""
        if required_ratio and actual_ratio < required_ratio:
            meets = False
            shortfall = (required_ratio * total) - non_federal_share
            notes = (
                f"Match shortfall: actual ratio {actual_ratio:.1%} < required {required_ratio:.1%}. "
                f"Need additional ${shortfall:,.2f} in non-federal match."
            )
        else:
            notes = f"Match requirement met: {actual_ratio:.1%} non-federal share."

        return MatchAnalysis(
            required=True,
            required_ratio=required_ratio,
            federal_share=federal_share,
            non_federal_share=non_federal_share,
            total_project=total,
            actual_ratio=round(actual_ratio, 4),
            meets_requirement=meets,
            cash_match=cash_match,
            in_kind_match=in_kind_match,
            notes=notes,
        )

    def check_category_reasonableness(
        self,
        category_totals: Dict[str, float],
        total_budget: float,
    ) -> List[Dict[str, Any]]:
        """Flag category allocations that may be unreasonable."""
        flags = []
        if total_budget <= 0:
            return flags

        # Typical allocation ranges (percentage of total budget)
        benchmarks = {
            "personnel": (0.30, 0.70, "Personnel typically 30-70% of total budget"),
            "fringe_benefits": (0.05, 0.40, "Fringe typically 5-40% of personnel costs"),
            "travel": (0.0, 0.15, "Travel typically under 15% of total budget"),
            "equipment": (0.0, 0.25, "Equipment typically under 25% of total budget"),
            "contractual": (0.0, 0.50, "Contractual typically under 50% of total budget"),
            "indirect": (0.0, 0.30, "Indirect costs typically under 30% of total budget"),
        }

        for category, amount in category_totals.items():
            pct = amount / total_budget
            if category in benchmarks:
                low, high, desc = benchmarks[category]
                if pct > high:
                    flags.append({
                        "category": category,
                        "amount": amount,
                        "percentage": round(pct * 100, 1),
                        "benchmark_high": round(high * 100, 1),
                        "flag": f"{category} at {pct:.1%} exceeds typical range. {desc}.",
                    })
                elif pct < low and amount > 0:
                    flags.append({
                        "category": category,
                        "amount": amount,
                        "percentage": round(pct * 100, 1),
                        "benchmark_low": round(low * 100, 1),
                        "flag": f"{category} at {pct:.1%} is below typical range. {desc}.",
                    })
        return flags

    def analyze_budget(
        self,
        application_id: str,
        budget_items: List[Dict[str, Any]],
        cost_sharing_required: bool = False,
        cost_sharing_ratio: Optional[float] = None,
        negotiated_indirect_rate: Optional[float] = None,
        cash_match: float = 0,
        in_kind_match: float = 0,
    ) -> BudgetAnalysisReport:
        """Perform complete budget analysis."""
        line_analyses = []
        unallowable = []
        prior_approval = []
        reasonableness_flags_list = []
        category_totals: Dict[str, float] = {}

        for item in budget_items:
            analysis = self.analyze_line_item(item)
            line_analyses.append(analysis)

            cat = analysis.category
            category_totals[cat] = category_totals.get(cat, 0) + analysis.total_amount

            if not analysis.is_allowable:
                unallowable.append({
                    "category": analysis.category,
                    "description": analysis.description,
                    "amount": analysis.total_amount,
                    "reason": analysis.allowability_notes,
                })
            if analysis.requires_prior_approval:
                prior_approval.append({
                    "category": analysis.category,
                    "description": analysis.description,
                    "amount": analysis.total_amount,
                    "reason": analysis.allowability_notes,
                })
            if analysis.reasonableness_flag:
                reasonableness_flags_list.append({
                    "category": analysis.category,
                    "description": analysis.description,
                    "flag": analysis.reasonableness_flag,
                })

        total_federal = sum(a.federal_amount for a in line_analyses)
        total_non_federal = sum(a.non_federal_amount for a in line_analyses)
        total_budget = total_federal + total_non_federal

        # Category reasonableness
        cat_flags = self.check_category_reasonableness(category_totals, total_budget)
        reasonableness_flags_list.extend(cat_flags)

        # Indirect cost analysis
        indirect_analysis = self.analyze_indirect_costs(budget_items, negotiated_indirect_rate)

        # Match analysis
        match_analysis = self.analyze_match(
            budget_items, cost_sharing_required, cost_sharing_ratio,
            cash_match, in_kind_match,
        )

        # Overall assessment
        issues = len(unallowable) + len(prior_approval) + len(reasonableness_flags_list)
        if not indirect_analysis.is_within_limits:
            issues += 1
        if not match_analysis.meets_requirement:
            issues += 1

        if issues == 0:
            overall = "Budget is well-constructed with no identified issues."
        elif issues <= 2:
            overall = f"Budget has {issues} minor issue(s) requiring attention."
        elif issues <= 5:
            overall = f"Budget has {issues} issues requiring revision or justification."
        else:
            overall = f"Budget has {issues} significant issues. Major revisions recommended."

        return BudgetAnalysisReport(
            application_id=application_id,
            total_federal=round(total_federal, 2),
            total_non_federal=round(total_non_federal, 2),
            total_budget=round(total_budget, 2),
            category_breakdown=category_totals,
            line_analyses=line_analyses,
            unallowable_costs=unallowable,
            prior_approval_needed=prior_approval,
            indirect_cost_analysis=indirect_analysis,
            match_analysis=match_analysis,
            reasonableness_flags=reasonableness_flags_list,
            overall_assessment=overall,
        )
