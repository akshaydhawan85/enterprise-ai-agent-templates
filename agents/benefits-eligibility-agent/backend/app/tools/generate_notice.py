"""Tool: Generate eligibility notice (approval/denial/change/adverse action)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from ..config import settings
from ..models import NoticeType, ProgramType
from .tool_registry import ToolDefinition


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "notice_type": {
            "type": "string",
            "enum": [n.value for n in NoticeType],
        },
        "program": {
            "type": "string",
            "enum": [p.value for p in ProgramType],
        },
        "applicant_name": {"type": "string"},
        "case_number": {"type": "string"},
        "effective_date": {"type": "string", "description": "YYYY-MM-DD"},
        "monthly_benefit": {"type": "number"},
        "denial_reasons": {
            "type": "array",
            "items": {"type": "string"},
        },
        "change_description": {"type": "string"},
        "previous_benefit": {"type": "number"},
        "language": {"type": "string", "description": "Notice language (default: English)"},
        "regulation_citation": {"type": "string"},
    },
    "required": ["notice_type", "program", "applicant_name"],
}


PROGRAM_FULL_NAMES = {
    ProgramType.SNAP: "Supplemental Nutrition Assistance Program (SNAP)",
    ProgramType.MEDICAID: "Medicaid",
    ProgramType.TANF: "Temporary Assistance for Needy Families (TANF)",
    ProgramType.HOUSING: "Housing Choice Voucher Program (Section 8)",
    ProgramType.LIHEAP: "Low Income Home Energy Assistance Program (LIHEAP)",
    ProgramType.WIC: "Special Supplemental Nutrition Program for Women, Infants, and Children (WIC)",
}

PROGRAM_REGULATIONS = {
    ProgramType.SNAP: "7 CFR 273",
    ProgramType.MEDICAID: "42 CFR 435",
    ProgramType.TANF: "45 CFR 261",
    ProgramType.HOUSING: "24 CFR 982",
    ProgramType.LIHEAP: "45 CFR 96",
    ProgramType.WIC: "7 CFR 246",
}


def _generate_approval_notice(
    prog: ProgramType,
    applicant_name: str,
    case_number: str,
    effective_date: date,
    monthly_benefit: float,
    regulation: str,
) -> str:
    """Generate an approval notice."""
    prog_name = PROGRAM_FULL_NAMES[prog]
    lines = [
        f"NOTICE OF APPROVAL",
        f"{'=' * 60}",
        f"",
        f"Date: {date.today().strftime('%B %d, %Y')}",
        f"To: {applicant_name}",
        f"Case Number: {case_number}",
        f"Program: {prog_name}",
        f"",
        f"Dear {applicant_name},",
        f"",
        f"This letter is to inform you that your application for {prog_name} has been APPROVED.",
        f"",
        f"Effective Date: {effective_date.strftime('%B %d, %Y')}",
    ]

    if monthly_benefit > 0:
        lines.append(f"Monthly Benefit Amount: ${monthly_benefit:,.2f}")

    if prog == ProgramType.SNAP:
        lines.extend([
            f"",
            f"Your benefits will be loaded onto your Electronic Benefit Transfer (EBT) card",
            f"on a monthly basis. If you have not received your EBT card, one will be mailed",
            f"to you within 5-7 business days.",
        ])
    elif prog == ProgramType.MEDICAID:
        lines.extend([
            f"",
            f"Your Medicaid coverage is now active. You will receive a Medicaid card",
            f"that you can use at any Medicaid-participating provider.",
        ])

    lines.extend([
        f"",
        f"IMPORTANT - YOUR RESPONSIBILITIES:",
        f"- Report changes in income, household composition, or address within 10 days",
        f"- Cooperate with periodic eligibility reviews (redetermination)",
        f"- Provide requested verification documents by stated deadlines",
        f"",
        f"Regulation: {regulation}",
        f"",
    ])

    lines.extend(_fair_hearing_rights(applicant_name))
    return "\n".join(lines)


def _generate_denial_notice(
    prog: ProgramType,
    applicant_name: str,
    case_number: str,
    denial_reasons: list[str],
    regulation: str,
) -> str:
    """Generate a denial notice."""
    prog_name = PROGRAM_FULL_NAMES[prog]
    lines = [
        f"NOTICE OF DENIAL",
        f"{'=' * 60}",
        f"",
        f"Date: {date.today().strftime('%B %d, %Y')}",
        f"To: {applicant_name}",
        f"Case Number: {case_number}",
        f"Program: {prog_name}",
        f"",
        f"Dear {applicant_name},",
        f"",
        f"This letter is to inform you that your application for {prog_name} has been DENIED.",
        f"",
        f"REASON(S) FOR DENIAL:",
    ]

    for i, reason in enumerate(denial_reasons, 1):
        lines.append(f"  {i}. {reason}")

    lines.extend([
        f"",
        f"This determination was made in accordance with {regulation}.",
        f"",
        f"If your circumstances change, you may reapply at any time.",
        f"",
    ])

    lines.extend(_fair_hearing_rights(applicant_name))
    return "\n".join(lines)


def _generate_adverse_action_notice(
    prog: ProgramType,
    applicant_name: str,
    case_number: str,
    effective_date: date,
    change_description: str,
    previous_benefit: float,
    new_benefit: float,
    regulation: str,
) -> str:
    """Generate an adverse action notice (benefit reduction or closure)."""
    prog_name = PROGRAM_FULL_NAMES[prog]
    mailing_date = date.today()
    # Adequate notice: at least 10 days before effective date
    min_effective = mailing_date + timedelta(days=settings.ADEQUATE_NOTICE_DAYS)
    if effective_date < min_effective:
        effective_date = min_effective

    lines = [
        f"NOTICE OF ADVERSE ACTION",
        f"{'=' * 60}",
        f"",
        f"Date: {mailing_date.strftime('%B %d, %Y')}",
        f"To: {applicant_name}",
        f"Case Number: {case_number}",
        f"Program: {prog_name}",
        f"",
        f"Dear {applicant_name},",
        f"",
        f"This letter is to inform you of a change to your {prog_name} benefits.",
        f"",
        f"ACTION BEING TAKEN:",
        f"  {change_description}",
        f"",
        f"Effective Date: {effective_date.strftime('%B %d, %Y')}",
    ]

    if previous_benefit > 0:
        lines.append(f"Previous Monthly Benefit: ${previous_benefit:,.2f}")
    if new_benefit >= 0:
        lines.append(f"New Monthly Benefit: ${new_benefit:,.2f}")

    lines.extend([
        f"",
        f"This action is being taken in accordance with {regulation}.",
        f"",
        f"IMPORTANT - AID PENDING:",
        f"If you request a fair hearing BEFORE the effective date of this action",
        f"({effective_date.strftime('%B %d, %Y')}), your benefits will continue at the",
        f"current level until the hearing decision is made.",
        f"",
    ])

    lines.extend(_fair_hearing_rights(applicant_name))
    return "\n".join(lines)


def _generate_change_notice(
    prog: ProgramType,
    applicant_name: str,
    case_number: str,
    effective_date: date,
    change_description: str,
    monthly_benefit: float,
    regulation: str,
) -> str:
    """Generate a change notice (non-adverse)."""
    prog_name = PROGRAM_FULL_NAMES[prog]
    lines = [
        f"NOTICE OF CHANGE",
        f"{'=' * 60}",
        f"",
        f"Date: {date.today().strftime('%B %d, %Y')}",
        f"To: {applicant_name}",
        f"Case Number: {case_number}",
        f"Program: {prog_name}",
        f"",
        f"Dear {applicant_name},",
        f"",
        f"This letter is to inform you of a change to your {prog_name} benefits.",
        f"",
        f"CHANGE:",
        f"  {change_description}",
        f"",
        f"Effective Date: {effective_date.strftime('%B %d, %Y')}",
        f"New Monthly Benefit: ${monthly_benefit:,.2f}",
        f"",
        f"Regulation: {regulation}",
        f"",
    ]

    lines.extend(_fair_hearing_rights(applicant_name))
    return "\n".join(lines)


def _fair_hearing_rights(applicant_name: str) -> list[str]:
    """Generate the fair hearing rights section."""
    return [
        f"YOUR RIGHT TO A FAIR HEARING:",
        f"{'─' * 40}",
        f"You have the right to request a fair hearing if you disagree with this decision.",
        f"Your request must be made within {settings.FAIR_HEARING_WINDOW_DAYS} days of the date of this notice.",
        f"",
        f"To request a hearing:",
        f"  - Call: 1-800-XXX-XXXX",
        f"  - Write to: Department of Social Services, Fair Hearing Unit",
        f"  - Visit your local office in person",
        f"",
        f"You may represent yourself or have someone represent you at the hearing.",
        f"You have the right to review your case file before the hearing.",
        f"",
        f"If you need this notice in another language or format, please contact us.",
    ]


async def generate_notice(
    notice_type: str,
    program: str,
    applicant_name: str,
    case_number: str = "PENDING",
    effective_date: str | None = None,
    monthly_benefit: float = 0,
    denial_reasons: list[str] | None = None,
    change_description: str = "",
    previous_benefit: float = 0,
    language: str = "English",
    regulation_citation: str | None = None,
) -> dict:
    """Generate an official eligibility notice."""
    prog = ProgramType(program)
    nt = NoticeType(notice_type)
    eff_date = date.fromisoformat(effective_date) if effective_date else date.today()
    regulation = regulation_citation or PROGRAM_REGULATIONS.get(prog, "")

    if nt == NoticeType.APPROVAL:
        content = _generate_approval_notice(
            prog, applicant_name, case_number, eff_date, monthly_benefit, regulation
        )
    elif nt == NoticeType.DENIAL:
        content = _generate_denial_notice(
            prog, applicant_name, case_number, denial_reasons or [], regulation
        )
    elif nt == NoticeType.ADVERSE_ACTION:
        content = _generate_adverse_action_notice(
            prog, applicant_name, case_number, eff_date,
            change_description, previous_benefit, monthly_benefit, regulation
        )
    elif nt == NoticeType.CHANGE:
        content = _generate_change_notice(
            prog, applicant_name, case_number, eff_date,
            change_description, monthly_benefit, regulation
        )
    elif nt == NoticeType.REDETERMINATION:
        content = (
            f"NOTICE OF REDETERMINATION\n{'=' * 60}\n\n"
            f"Date: {date.today().strftime('%B %d, %Y')}\n"
            f"To: {applicant_name}\n"
            f"Case Number: {case_number}\n"
            f"Program: {PROGRAM_FULL_NAMES[prog]}\n\n"
            f"Your {PROGRAM_FULL_NAMES[prog]} benefits are due for review.\n"
            f"Please complete the enclosed redetermination form and return it by {eff_date.strftime('%B %d, %Y')}.\n\n"
            f"Failure to complete this review may result in closure of your benefits.\n"
        )
    else:
        content = f"Notice type '{notice_type}' generated for {applicant_name}."

    mailing_date = date.today()
    if nt == NoticeType.ADVERSE_ACTION:
        min_eff = mailing_date + timedelta(days=settings.ADEQUATE_NOTICE_DAYS)
        if eff_date < min_eff:
            eff_date = min_eff

    return {
        "notice_type": notice_type,
        "program": program,
        "applicant_name": applicant_name,
        "case_number": case_number,
        "effective_date": eff_date.isoformat(),
        "mailing_date": mailing_date.isoformat(),
        "language": language,
        "includes_fair_hearing_rights": True,
        "regulation_citation": regulation,
        "content": content,
    }


def create_generate_notice_tool() -> ToolDefinition:
    return ToolDefinition(
        name="generate_notice",
        description=(
            "Generate an official eligibility notice (approval, denial, adverse action, "
            "change, or redetermination). Includes fair hearing rights, regulation citations, "
            "and adequate notice requirements for adverse actions (10-day rule)."
        ),
        input_schema=INPUT_SCHEMA,
        handler=generate_notice,
    )
