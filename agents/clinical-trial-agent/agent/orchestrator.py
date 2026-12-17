"""
Agent orchestrator using Amazon Bedrock Converse API.

Implements a multi-round tool-calling loop (up to MAX_AGENT_ROUNDS).
PHI-aware: de-identifies all patient data before sending to the LLM
and re-identifies on response for internal use only.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

import boto3

from agent.system_prompt import get_system_prompt
from agent.tools import TOOL_SPECS, ToolExecutor
from config import get_settings
from integrations.clinical_trials import ClinicalTrialsClient
from integrations.fhir_client import FHIRClient
from models.schemas import (
    AuditAction,
    Match,
    MatchRequest,
    MatchResponse,
    MatchStatus,
    Role,
    UserContext,
)
from phi.anonymizer import PHIAnonymizer
from phi.audit import AuditLogger
from phi.consent import ConsentManager, ConsentPurpose
from model_gateway import create_client

logger = logging.getLogger(__name__)


class OrchestratorError(Exception):
    """Raised when the orchestrator encounters an unrecoverable error."""
    pass


class AgentOrchestrator:
    """
    Multi-round agent loop using Bedrock Converse API.

    Flow:
    1. Receive a match request with a patient ID.
    2. Verify consent for research use.
    3. De-identify the patient ID into a token.
    4. Build the initial user message.
    5. Call Bedrock Converse in a loop, executing tool calls as needed.
    6. Collect results and build the MatchResponse.
    """

    def __init__(
        self,
        fhir_client: FHIRClient | None = None,
        trials_client: ClinicalTrialsClient | None = None,
        anonymizer: PHIAnonymizer | None = None,
        audit_logger: AuditLogger | None = None,
        consent_manager: ConsentManager | None = None,
    ) -> None:
        self._settings = get_settings()
        self._fhir = fhir_client or FHIRClient()
        self._trials = trials_client or ClinicalTrialsClient()
        self._anonymizer = anonymizer or PHIAnonymizer()
        self._audit = audit_logger or AuditLogger()
        self._consent = consent_manager or ConsentManager()
        self._tool_executor = ToolExecutor(self._fhir, self._trials, self._anonymizer)

        # Initialize Bedrock client.
        session = boto3.Session(
            region_name=self._settings.AWS_REGION,
            aws_access_key_id=self._settings.AWS_ACCESS_KEY_ID or None,
            aws_secret_access_key=self._settings.AWS_SECRET_ACCESS_KEY or None,
        )
        self._bedrock = create_client(bedrock_factory=lambda: session.client("bedrock-runtime"))
        self._model_id = self._settings.BEDROCK_MODEL_ID
        self._max_tokens = self._settings.BEDROCK_MAX_TOKENS
        self._max_rounds = self._settings.MAX_AGENT_ROUNDS

    async def run_match(
        self,
        request: MatchRequest,
        user: UserContext,
    ) -> MatchResponse:
        """
        Execute the full patient-trial matching workflow.

        Args:
            request: The match request containing patient ID and search criteria.
            user: The authenticated user context.

        Returns:
            MatchResponse with match results.
        """
        match_id = str(uuid.uuid4())

        # ── Step 1: Verify patient consent ──────────────────────────────
        consent_ok = await self._consent.check_consent(
            request.patient_id, ConsentPurpose.RESEARCH
        )
        if not consent_ok:
            await self._audit.log(
                user_id=user.user_id,
                user_role=user.role,
                action=AuditAction.MATCH,
                resource_type="Patient",
                resource_id=request.patient_id,
                patient_id=request.patient_id,
                justification="Match request denied — no research consent",
                ip_address=user.ip_address,
                session_id=user.session_id,
            )
            return MatchResponse(
                match_id=match_id,
                patient_token="REDACTED",
                status=MatchStatus.NO_MATCH,
                message="Patient has not consented to research use of their data.",
            )

        # ── Step 2: De-identify patient ─────────────────────────────────
        patient_token = await self._anonymizer.create_patient_token(
            request.patient_id
        )

        # Audit the de-identification.
        await self._audit.log(
            user_id=user.user_id,
            user_role=user.role,
            action=AuditAction.DE_IDENTIFY,
            resource_type="Patient",
            resource_id=patient_token,
            patient_id=request.patient_id,
            justification=f"De-identifying patient for trial matching (match_id={match_id})",
            ip_address=user.ip_address,
            session_id=user.session_id,
        )

        # ── Step 3: Build initial message ───────────────────────────────
        user_message = self._build_user_message(request, patient_token)

        # ── Step 4: Run agent loop ──────────────────────────────────────
        messages: list[dict[str, Any]] = [
            {"role": "user", "content": [{"text": user_message}]},
        ]

        final_text = ""
        tool_results_collected: list[dict[str, Any]] = []

        for round_num in range(1, self._max_rounds + 1):
            logger.info(
                "Agent round %d/%d for match_id=%s",
                round_num,
                self._max_rounds,
                match_id,
            )

            # Call Bedrock Converse.
            response = await self._call_bedrock(messages)

            stop_reason = response.get("stopReason", "end_turn")
            output = response.get("output", {})
            message = output.get("message", {})
            content_blocks = message.get("content", [])

            # Add assistant message to conversation.
            messages.append({"role": "assistant", "content": content_blocks})

            # Check if the model wants to use tools.
            if stop_reason == "tool_use":
                tool_use_results = await self._process_tool_calls(
                    content_blocks, user, match_id
                )
                # Add tool results as a user message.
                messages.append({
                    "role": "user",
                    "content": tool_use_results,
                })
                tool_results_collected.extend(tool_use_results)
            else:
                # Model is done — extract final text.
                for block in content_blocks:
                    if "text" in block:
                        final_text += block["text"]
                break

        # ── Step 5: Parse and build response ────────────────────────────
        matches = self._parse_matches(
            tool_results_collected, patient_token, match_id
        )

        status = MatchStatus.MATCHED if matches else MatchStatus.NO_MATCH
        if any(m.status == MatchStatus.REVIEW_REQUIRED for m in matches):
            status = MatchStatus.REVIEW_REQUIRED

        # Audit the match result.
        await self._audit.log(
            user_id=user.user_id,
            user_role=user.role,
            action=AuditAction.MATCH,
            resource_type="Match",
            resource_id=match_id,
            patient_id=request.patient_id,
            justification=f"Trial matching completed: {len(matches)} matches found",
            ip_address=user.ip_address,
            session_id=user.session_id,
            details={
                "num_matches": len(matches),
                "status": status.value,
            },
        )

        return MatchResponse(
            match_id=match_id,
            patient_token=patient_token,
            status=status,
            matches=matches,
            message=final_text or None,
        )

    # ── Bedrock Converse call ───────────────────────────────────────────

    async def _call_bedrock(
        self, messages: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Call the Bedrock Converse API.

        Uses synchronous boto3 client in an executor to avoid blocking
        the event loop.
        """
        import asyncio

        loop = asyncio.get_event_loop()

        def _invoke() -> dict[str, Any]:
            return self._bedrock.converse(
                modelId=self._model_id,
                messages=messages,
                system=[{"text": get_system_prompt()}],
                toolConfig={"tools": TOOL_SPECS},
                inferenceConfig={
                    "maxTokens": self._max_tokens,
                    "temperature": self._settings.BEDROCK_TEMPERATURE,
                },
            )

        response = await loop.run_in_executor(None, _invoke)
        return response

    # ── Tool call processing ────────────────────────────────────────────

    async def _process_tool_calls(
        self,
        content_blocks: list[dict[str, Any]],
        user: UserContext,
        match_id: str,
    ) -> list[dict[str, Any]]:
        """
        Process tool_use blocks from the model response.
        Execute each tool and return results in the format expected by Converse.
        """
        tool_results: list[dict[str, Any]] = []

        for block in content_blocks:
            if "toolUse" not in block:
                continue

            tool_use = block["toolUse"]
            tool_use_id = tool_use["toolUseId"]
            tool_name = tool_use["name"]
            tool_input = tool_use.get("input", {})

            logger.info(
                "Executing tool: %s (id=%s) for match_id=%s",
                tool_name,
                tool_use_id,
                match_id,
            )

            # Audit the tool execution.
            await self._audit.log(
                user_id=user.user_id,
                user_role=user.role,
                action=AuditAction.VIEW,
                resource_type="Tool",
                resource_id=f"{tool_name}:{tool_use_id}",
                justification=f"Agent tool call during matching (match_id={match_id})",
                ip_address=user.ip_address,
                session_id=user.session_id,
            )

            # Execute the tool.
            result = await self._tool_executor.execute(tool_name, tool_input)

            # De-identify the result before sending back to the model.
            safe_result = await self._anonymizer.de_identify_record(result)

            tool_results.append({
                "toolResult": {
                    "toolUseId": tool_use_id,
                    "content": [{"json": safe_result}],
                },
            })

        return tool_results

    # ── Message building ────────────────────────────────────────────────

    @staticmethod
    def _build_user_message(request: MatchRequest, patient_token: str) -> str:
        """Build the initial user message for the agent."""
        parts = [
            f"Please find clinical trial matches for patient {patient_token}.",
        ]
        if request.condition_query:
            parts.append(f"Primary condition of interest: {request.condition_query}.")
        if request.location_state:
            parts.append(f"Preferred trial location: {request.location_state}.")
        parts.append(f"Return up to {request.max_results} matches.")
        parts.append(
            "\nPlease follow the standard workflow: "
            "1) Search patient records, "
            "2) Search for relevant trials, "
            "3) Assess eligibility for each trial, "
            "4) Check contraindications, "
            "5) Calculate matching scores, "
            "6) Submit high-scoring matches for IRB review if appropriate."
        )
        return " ".join(parts)

    # ── Result parsing ──────────────────────────────────────────────────

    def _parse_matches(
        self,
        tool_results: list[dict[str, Any]],
        patient_token: str,
        match_id: str,
    ) -> list[Match]:
        """
        Parse tool results to extract structured Match objects.

        Looks for scoring tool results that contain overall_score and
        trial information.
        """
        matches: list[Match] = []

        for result_block in tool_results:
            tool_result = result_block.get("toolResult", {})
            content_list = tool_result.get("content", [])

            for content in content_list:
                data = content.get("json", {})

                # Look for scoring results.
                if "overall_score" in data and "status" in data:
                    score = data.get("overall_score", 0.0)
                    status_str = data.get("status", "no_match")

                    match_status = MatchStatus.NO_MATCH
                    if status_str == "potential_match":
                        match_status = MatchStatus.MATCHED
                    elif status_str == "review_required":
                        match_status = MatchStatus.REVIEW_REQUIRED

                    inclusion_scores = [
                        CriterionScore(**r)
                        for r in data.get("inclusion_results", [])
                        if isinstance(r, dict) and "criterion_text" in r
                    ]
                    exclusion_scores = [
                        CriterionScore(**r)
                        for r in data.get("exclusion_results", [])
                        if isinstance(r, dict) and "criterion_text" in r
                    ]

                    match = Match(
                        match_id=f"{match_id}-{len(matches)}",
                        patient_token=patient_token,
                        nct_id=data.get("nct_id", "unknown"),
                        overall_score=score,
                        status=match_status,
                        inclusion_scores=inclusion_scores,
                        exclusion_scores=exclusion_scores,
                        recommendation=data.get("recommendation"),
                    )
                    matches.append(match)

                # Look for trial search results to enrich matches.
                if "trials" in data:
                    # Store trial info for later enrichment.
                    pass

        return matches
