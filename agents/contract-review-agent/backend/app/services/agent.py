"""Bedrock Converse agent loop with multi-turn tool calling.

Orchestrates the full contract review flow: clause extraction, risk analysis,
obligation tracking, playbook checking, market comparison, missing clause
detection, redline generation, and executive summary.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.models import (
    Clause,
    Contract,
    ContractStatus,
    ContractType,
    Review,
    Risk,
    RiskLevel,
)
from app.schemas import ExecutiveSummary
from app.services.clause_extractor import ClauseExtractor
from app.services.comparison_engine import ComparisonEngine
from app.services.obligation_tracker import ObligationTracker
from app.services.playbook_engine import PlaybookEngine
from app.services.redline_generator import RedlineGenerator
from app.services.risk_analyzer import RiskAnalyzer
from app.tools.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)
settings = get_settings()


class ContractReviewAgent:
    """Multi-turn agent that uses Bedrock Claude with tool calling for contract review."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.tool_registry = ToolRegistry(db)
        self.conversation_history: list[dict[str, Any]] = []

    async def run_full_review(
        self,
        contract_id: uuid.UUID,
        review_id: uuid.UUID,
        run_clause_extraction: bool = True,
        run_risk_analysis: bool = True,
        run_obligation_tracking: bool = True,
        run_playbook_check: bool = True,
        run_market_comparison: bool = True,
        run_missing_clause_detection: bool = True,
        run_redline_generation: bool = True,
    ) -> Review:
        """Execute the full contract review pipeline."""
        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        review_result = await self.db.execute(select(Review).where(Review.id == review_id))
        review = review_result.scalar_one_or_none()
        if not review:
            raise ValueError(f"Review {review_id} not found")

        contract.status = ContractStatus.ANALYZING
        conversation_log = []

        try:
            # Step 1: Clause extraction
            clauses = []
            if run_clause_extraction:
                logger.info(f"[Review {review_id}] Extracting clauses...")
                extractor = ClauseExtractor(self.db)
                clauses = await extractor.extract_clauses(contract_id)
                conversation_log.append({
                    "step": "clause_extraction",
                    "clauses_found": len(clauses),
                    "types": list({c.clause_type for c in clauses}),
                })
                review.clause_count = len(clauses)

            # Step 2: Risk analysis
            risks = []
            if run_risk_analysis:
                logger.info(f"[Review {review_id}] Analyzing risks...")
                analyzer = RiskAnalyzer(self.db)
                risks = await analyzer.analyze_risks(contract_id)
                conversation_log.append({
                    "step": "risk_analysis",
                    "risks_found": len(risks),
                    "critical": sum(1 for r in risks if r.risk_level == RiskLevel.CRITICAL),
                    "high": sum(1 for r in risks if r.risk_level == RiskLevel.HIGH),
                })
                review.risk_count = len(risks)

            # Step 3: Obligation tracking
            obligations = []
            if run_obligation_tracking:
                logger.info(f"[Review {review_id}] Tracking obligations...")
                tracker = ObligationTracker(self.db)
                obligations = await tracker.extract_obligations(contract_id)
                conversation_log.append({
                    "step": "obligation_tracking",
                    "obligations_found": len(obligations),
                })
                review.obligation_count = len(obligations)

            # Step 4: Playbook check
            playbook_results = []
            if run_playbook_check:
                logger.info(f"[Review {review_id}] Checking playbook...")
                engine = PlaybookEngine(self.db)
                playbook_results = await engine.check_clauses(contract_id)
                conversation_log.append({
                    "step": "playbook_check",
                    "results": len(playbook_results),
                    "actions": {
                        action: sum(1 for r in playbook_results if r.get("action") == action)
                        for action in ["accept", "negotiate", "escalate", "reject"]
                    },
                })

            # Step 5: Market comparison
            if run_market_comparison:
                logger.info(f"[Review {review_id}] Comparing with market...")
                comp_engine = ComparisonEngine(self.db)
                comparison = await comp_engine.get_comparison_report(contract_id)
                conversation_log.append({
                    "step": "market_comparison",
                    "comparisons": len(comparison.comparisons),
                    "overall_deviation": comparison.overall_deviation,
                })

            # Step 6: Missing clause detection
            missing = []
            if run_missing_clause_detection:
                logger.info(f"[Review {review_id}] Detecting missing clauses...")
                missing = await self._detect_missing_clauses(contract, clauses)
                conversation_log.append({
                    "step": "missing_clause_detection",
                    "missing_clauses": missing,
                })
                review.missing_clauses = missing

            # Step 7: Redline generation
            redlines = []
            if run_redline_generation:
                logger.info(f"[Review {review_id}] Generating redlines...")
                generator = RedlineGenerator(self.db)
                redlines = await generator.generate_redlines(contract_id)
                conversation_log.append({
                    "step": "redline_generation",
                    "redlines_generated": len(redlines),
                })
                review.redline_count = len(redlines)

            # Finalize review
            review.status = "completed"
            review.completed_at = datetime.now(timezone.utc)
            review.agent_conversation = conversation_log
            review.overall_risk_score = contract.aggregate_risk
            review.overall_risk_level = contract.aggregate_risk_level

            # Generate summary
            review.summary = self._build_review_summary(
                clauses, risks, obligations, playbook_results, missing, redlines
            )

            contract.status = ContractStatus.REVIEWED
            await self.db.flush()

            logger.info(f"[Review {review_id}] Review completed successfully")
            return review

        except Exception as exc:
            logger.error(f"[Review {review_id}] Review failed: {exc}", exc_info=True)
            review.status = "failed"
            review.summary = f"Analysis failed: {str(exc)}"
            contract.status = ContractStatus.UPLOADED
            await self.db.flush()
            raise

    async def _detect_missing_clauses(
        self, contract: Contract, clauses: list[Clause]
    ) -> list[str]:
        """Detect standard clauses that are absent from the contract."""
        from app.services.clause_extractor import ClauseExtractor

        extractor = ClauseExtractor(self.db)
        expected_types = extractor.get_clause_types_for_contract_type(contract.contract_type.value)
        present_types = {c.clause_type for c in clauses}
        missing = [ct for ct in expected_types if ct not in present_types]
        return missing

    def _build_review_summary(
        self,
        clauses: list,
        risks: list,
        obligations: list,
        playbook_results: list,
        missing: list,
        redlines: list,
    ) -> str:
        """Build a human-readable review summary."""
        parts = []
        parts.append(f"Contract review completed. Found {len(clauses)} clauses, "
                      f"{len(risks)} risk items, and {len(obligations)} obligations.")

        critical = [r for r in risks if r.risk_level == RiskLevel.CRITICAL]
        high = [r for r in risks if r.risk_level == RiskLevel.HIGH]
        if critical:
            parts.append(f"CRITICAL RISKS ({len(critical)}): " +
                         "; ".join(r.description for r in critical))
        if high:
            parts.append(f"HIGH RISKS ({len(high)}): " +
                         "; ".join(r.description for r in high[:5]))

        reject_count = sum(1 for r in playbook_results if r.get("action") == "reject")
        escalate_count = sum(1 for r in playbook_results if r.get("action") == "escalate")
        if reject_count:
            parts.append(f"{reject_count} clause(s) recommended for REJECTION per playbook.")
        if escalate_count:
            parts.append(f"{escalate_count} clause(s) require ESCALATION.")

        if missing:
            parts.append(f"Missing standard clauses: {', '.join(m.replace('_', ' ') for m in missing[:10])}.")

        parts.append(f"Generated {len(redlines)} redline suggestions.")

        return " ".join(parts)

    async def run_agent_loop(self, contract_id: uuid.UUID, user_message: str) -> str:
        """Run a single turn of the agent loop with Bedrock Converse.

        This method supports multi-turn conversations where the model can
        call tools to analyze specific aspects of the contract.
        """
        import boto3

        from app.model_gateway import create_client

        # Bedrock by default; set MODEL_PROVIDER=anthropic|openai to switch (see app/model_gateway.py).
        client = create_client(
            bedrock_factory=lambda: boto3.client("bedrock-runtime", region_name=settings.aws_region)
        )

        # Build tool definitions
        tool_config = self.tool_registry.get_tool_config()

        system_prompt = (
            "You are an expert contract review AI assistant. You help legal teams analyze contracts "
            "by extracting clauses, identifying risks, tracking obligations, and suggesting redlines. "
            "Use the available tools to analyze the contract when asked. Provide clear, actionable "
            "advice backed by specific clause references."
        )

        self.conversation_history.append({
            "role": "user",
            "content": [{"text": f"Contract ID: {contract_id}\n\n{user_message}"}],
        })

        max_turns = 10
        for turn in range(max_turns):
            response = client.converse(
                modelId=settings.bedrock_model_id,
                messages=self.conversation_history,
                system=[{"text": system_prompt}],
                toolConfig=tool_config,
                inferenceConfig={"maxTokens": settings.bedrock_max_tokens, "temperature": settings.bedrock_temperature},
            )

            output = response["output"]["message"]
            self.conversation_history.append(output)

            # Check if model wants to use a tool
            stop_reason = response.get("stopReason", "end_turn")
            if stop_reason == "tool_use":
                tool_results = []
                for block in output.get("content", []):
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        tool_result = await self.tool_registry.execute_tool(
                            tool_name=tool_use["name"],
                            tool_input=tool_use["input"],
                            contract_id=contract_id,
                        )
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use["toolUseId"],
                                "content": [{"text": json.dumps(tool_result, default=str)}],
                            }
                        })

                self.conversation_history.append({
                    "role": "user",
                    "content": tool_results,
                })
                continue
            else:
                # Model finished; extract text response
                for block in output.get("content", []):
                    if "text" in block:
                        return block["text"]
                return "Analysis complete."

        return "Agent reached maximum turns. Please refine your request."

    async def generate_executive_summary(self, contract: Contract) -> ExecutiveSummary:
        """Generate a structured executive summary of the contract."""
        clauses = contract.clauses if hasattr(contract, "clauses") else []
        risks = contract.risks if hasattr(contract, "risks") else []
        obligations = contract.obligations if hasattr(contract, "obligations") else []

        # Key terms extraction
        key_terms = {}
        for clause in clauses:
            if clause.clause_type in ("term_duration", "payment_terms", "pricing",
                                       "limitation_of_liability", "governing_law"):
                key_terms[clause.clause_type.replace("_", " ").title()] = clause.text[:200]

        # Critical issues
        critical_issues = [
            f"{r.description} (Score: {r.score:.2f})" for r in risks
            if r.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH)
        ]

        # Recommended actions
        actions = []
        for risk in sorted(risks, key=lambda r: r.score, reverse=True)[:5]:
            if risk.recommendation:
                actions.append(risk.recommendation)

        # Missing clauses
        extractor = ClauseExtractor(self.db)
        expected = extractor.get_clause_types_for_contract_type(contract.contract_type.value)
        present = {c.clause_type for c in clauses}
        missing = [ct.replace("_", " ").title() for ct in expected if ct not in present]

        # Negotiation priorities
        engine = PlaybookEngine(self.db)
        playbook_results = await engine.check_clauses(contract.id)
        priorities = [
            f"{r['clause_type'].replace('_', ' ').title()}: {r['reason']}"
            for r in playbook_results
            if r["action"] in ("reject", "escalate")
        ]

        return ExecutiveSummary(
            contract_id=contract.id,
            contract_type=contract.contract_type,
            counterparty=contract.counterparty,
            key_terms=key_terms,
            overall_risk=contract.aggregate_risk_level or RiskLevel.MEDIUM,
            critical_issues=critical_issues[:10],
            recommended_actions=actions[:10],
            missing_clauses=missing[:10],
            negotiation_priorities=priorities[:10],
        )
