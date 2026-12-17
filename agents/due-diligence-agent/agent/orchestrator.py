"""
Pipeline orchestrator agent.

Coordinates the full diligence workflow:
  ingestion -> analysis -> synthesis

Uses Amazon Bedrock Converse API with tool use for agentic execution.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

import boto3
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent.system_prompt import get_system_prompt
from agent.tools import TOOL_DEFINITIONS
from analysis.cross_reference import CrossReferenceEngine
from analysis.red_flags import RedFlagDetector
from auth.deal_isolation import DealIsolationContext
from config import settings
from models.schemas import (
    Document,
    DocumentStatus,
    DealRoom,
    Finding,
    FindingCreate,
    FindingStatus,
    FindingUpdate,
    RedFlagCategory,
    FindingSeverity,
)
from pipeline.embeddings import EmbeddingService
from pipeline.extraction import ClauseExtractor
from pipeline.ingestion import DocumentParser
from reports.generator import ReportGenerator
from review.workflow import ReviewWorkflowService
from model_gateway import create_client

logger = structlog.get_logger()


class DiligenceOrchestrator:
    """Orchestrates the full M&A due diligence pipeline."""

    def __init__(
        self,
        db: AsyncSession,
        deal_context: DealIsolationContext,
        bedrock_client=None,
        model_id: str | None = None,
    ):
        self.db = db
        self.deal_context = deal_context
        self.bedrock = bedrock_client or create_client(bedrock_factory=lambda: boto3.client(
            "bedrock-runtime", region_name=settings.aws_region
        ))
        self.model_id = model_id or settings.bedrock_model_id

        # Initialize services
        self.parser = DocumentParser()
        self.embedding_service = EmbeddingService(db, self.bedrock)
        self.extractor = ClauseExtractor(db, self.embedding_service, self.bedrock)
        self.red_flag_detector = RedFlagDetector(db, self.embedding_service, self.bedrock)
        self.cross_ref_engine = CrossReferenceEngine(db, self.embedding_service, self.bedrock)
        self.report_generator = ReportGenerator(db, self.bedrock)
        self.review_service = ReviewWorkflowService(db)

    async def run_full_pipeline(
        self,
        document_ids: list[str] | None = None,
        categories: list[RedFlagCategory] | None = None,
    ) -> dict:
        """Run the complete diligence pipeline: ingest -> analyze -> report."""
        deal_room = await self.db.get(DealRoom, self.deal_context.deal_room_id)
        if not deal_room:
            raise ValueError("Deal room not found.")

        logger.info(
            "pipeline_starting",
            deal_room_id=self.deal_context.deal_room_id,
            deal_name=deal_room.name,
        )

        # Phase 1: Process any unprocessed documents
        ingestion_results = await self._run_ingestion(document_ids)

        # Phase 2: Extract clauses from all processed documents
        extraction_results = await self._run_extraction(document_ids)

        # Phase 3: Detect red flags
        red_flags = await self.red_flag_detector.scan_all_categories(
            deal_context=self.deal_context,
            categories=categories,
            document_ids=document_ids,
        )

        # Phase 4: Create findings from red flags
        findings = await self.red_flag_detector.create_findings_from_flags(
            red_flags, self.deal_context
        )

        # Phase 5: Run cross-reference checks
        cross_refs = await self.cross_ref_engine.run_all_checks(self.deal_context)
        cross_ref_findings = await self.cross_ref_engine.create_findings_from_cross_refs(
            cross_refs, self.deal_context
        )

        # Phase 6: Auto-submit all findings for review
        all_finding_ids = [f.id for f in findings + cross_ref_findings]
        await self.review_service.bulk_submit(all_finding_ids, submitted_by="agent")

        # Phase 7: Generate report
        report = await self.report_generator.generate_full_report(
            self.deal_context, include_draft=True
        )

        logger.info(
            "pipeline_complete",
            deal_room_id=self.deal_context.deal_room_id,
            documents_processed=ingestion_results["processed"],
            red_flags_found=len(red_flags),
            findings_created=len(findings),
            cross_ref_findings=len(cross_ref_findings),
        )

        return {
            "ingestion": ingestion_results,
            "extraction": extraction_results,
            "red_flags": len(red_flags),
            "findings": len(findings),
            "cross_references": len(cross_ref_findings),
            "report": report["metadata"],
        }

    async def _run_ingestion(self, document_ids: list[str] | None) -> dict:
        """Process unprocessed documents."""
        query = select(Document).where(
            Document.deal_room_id == self.deal_context.deal_room_id,
            Document.status == DocumentStatus.PENDING,
        )
        if document_ids:
            query = query.where(Document.id.in_(document_ids))

        result = await self.db.execute(query)
        pending_docs = list(result.scalars())

        processed = 0
        failed = 0

        for doc in pending_docs:
            try:
                doc.status = DocumentStatus.PROCESSING
                await self.db.commit()

                # Parse the document
                parsed = await self.parser.parse_document(doc, self.deal_context)

                # Update document metadata
                doc.page_count = parsed.metadata.page_count
                doc.doc_type = parsed.metadata.doc_type_hint
                doc.metadata_extracted = {
                    "title": parsed.metadata.title,
                    "author": parsed.metadata.author,
                    "parties": parsed.metadata.parties,
                    "word_count": parsed.metadata.word_count,
                    "has_signatures": parsed.metadata.has_signatures,
                }

                # Embed and store chunks
                await self.embedding_service.embed_and_store(
                    document_id=doc.id,
                    chunks=parsed.chunks,
                    deal_context=self.deal_context,
                )

                doc.status = DocumentStatus.PROCESSED
                from datetime import datetime, timezone
                doc.processed_at = datetime.now(timezone.utc)
                await self.db.commit()
                processed += 1

            except Exception as e:
                doc.status = DocumentStatus.FAILED
                doc.error_message = str(e)[:2000]
                await self.db.commit()
                failed += 1
                logger.error(
                    "document_processing_failed",
                    document_id=doc.id,
                    error=str(e),
                    exc_info=True,
                )

        return {"pending": len(pending_docs), "processed": processed, "failed": failed}

    async def _run_extraction(self, document_ids: list[str] | None) -> dict:
        """Extract clauses from processed documents."""
        query = select(Document).where(
            Document.deal_room_id == self.deal_context.deal_room_id,
            Document.status == DocumentStatus.PROCESSED,
        )
        if document_ids:
            query = query.where(Document.id.in_(document_ids))

        result = await self.db.execute(query)
        docs = list(result.scalars())

        total_clauses = 0
        for doc in docs:
            try:
                extraction = await self.extractor.extract_from_document(
                    doc, self.deal_context
                )
                total_clauses += len(extraction.clauses)
            except Exception as e:
                logger.error(
                    "extraction_failed",
                    document_id=doc.id,
                    error=str(e),
                )

        return {"documents": len(docs), "clauses_extracted": total_clauses}

    async def run_agent_conversation(
        self,
        user_message: str,
        conversation_history: list[dict] | None = None,
    ) -> dict:
        """Run an interactive agent conversation with tool use.

        This allows users to ask questions about the deal and have the agent
        use tools to search, analyze, and create findings interactively.
        """
        deal_room = await self.db.get(DealRoom, self.deal_context.deal_room_id)
        deal_name = deal_room.name if deal_room else "Unknown Deal"
        deal_type = deal_room.deal_type if deal_room else "general"

        system_prompt = get_system_prompt(deal_type, deal_name)

        messages = conversation_history or []
        messages.append({"role": "user", "content": [{"text": user_message}]})

        max_turns = 10
        for turn in range(max_turns):
            response = self.bedrock.converse(
                modelId=self.model_id,
                messages=messages,
                system=[{"text": system_prompt}],
                toolConfig={"tools": TOOL_DEFINITIONS},
                inferenceConfig={"maxTokens": 4096, "temperature": 0.3},
            )

            output = response["output"]["message"]
            messages.append(output)

            # Check if the model wants to use tools
            stop_reason = response["stopReason"]

            if stop_reason == "tool_use":
                # Process all tool calls
                tool_results = []
                for block in output["content"]:
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        result = await self._execute_tool(
                            tool_use["name"], tool_use["input"]
                        )
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use["toolUseId"],
                                "content": [{"json": result}],
                            }
                        })

                messages.append({"role": "user", "content": tool_results})
            else:
                # Model is done -- extract final text response
                final_text = ""
                for block in output["content"]:
                    if "text" in block:
                        final_text += block["text"]
                return {
                    "response": final_text,
                    "messages": messages,
                    "turns_used": turn + 1,
                }

        return {
            "response": "Reached maximum tool-use turns. Please refine your question.",
            "messages": messages,
            "turns_used": max_turns,
        }

    async def _execute_tool(self, tool_name: str, tool_input: dict) -> dict:
        """Execute a tool call and return the result."""
        try:
            if tool_name == "search_documents":
                results = await self.embedding_service.search_hybrid(
                    query=tool_input["query"],
                    deal_context=self.deal_context,
                    doc_type=tool_input.get("doc_type"),
                    document_ids=tool_input.get("document_ids"),
                    top_k=min(tool_input.get("top_k", 10), 50),
                )
                return {
                    "results": [
                        {
                            "chunk_id": r.chunk_id,
                            "document_id": r.document_id,
                            "filename": r.filename,
                            "content": r.content[:500],
                            "page_start": r.page_start,
                            "page_end": r.page_end,
                            "section_title": r.section_title,
                            "score": round(r.score, 4),
                        }
                        for r in results
                    ]
                }

            elif tool_name == "extract_clauses":
                clauses = await self.extractor.search_and_extract(
                    query=tool_input["query"],
                    deal_context=self.deal_context,
                    clause_types=tool_input.get("clause_types"),
                )
                return {
                    "clauses": [
                        {
                            "clause_type": c.clause_type,
                            "title": c.title,
                            "summary": c.summary,
                            "parties": c.parties,
                            "obligations": c.obligations,
                            "dates": c.dates,
                            "amounts": c.amounts,
                            "document": c.filename,
                            "page": c.page,
                            "exact_quote": c.exact_quote[:300],
                            "confidence": c.confidence,
                        }
                        for c in clauses
                    ]
                }

            elif tool_name == "detect_red_flags":
                categories = None
                if tool_input.get("categories"):
                    categories = [
                        RedFlagCategory(c) for c in tool_input["categories"]
                    ]
                flags = await self.red_flag_detector.scan_all_categories(
                    deal_context=self.deal_context,
                    categories=categories,
                    document_ids=tool_input.get("document_ids"),
                )
                findings = await self.red_flag_detector.create_findings_from_flags(
                    flags, self.deal_context
                )
                return {
                    "red_flags_found": len(flags),
                    "findings_created": len(findings),
                    "summary": [
                        {
                            "finding_id": f.id,
                            "title": f.title,
                            "category": f.category.value,
                            "severity": f.severity.value,
                        }
                        for f in findings
                    ],
                }

            elif tool_name == "cross_reference_findings":
                cross_refs = await self.cross_ref_engine.run_all_checks(
                    self.deal_context
                )
                findings = await self.cross_ref_engine.create_findings_from_cross_refs(
                    cross_refs, self.deal_context
                )
                return {
                    "cross_references_found": len(cross_refs),
                    "findings_created": len(findings),
                    "summary": [
                        {
                            "title": cr.title,
                            "relationship": cr.relationship,
                            "severity": cr.severity.value,
                        }
                        for cr in cross_refs
                    ],
                }

            elif tool_name == "get_deal_summary":
                report = await self.report_generator.generate_full_report(
                    self.deal_context, include_draft=True
                )
                return {
                    "metadata": report["metadata"],
                    "risk_dashboard": report["risk_dashboard"],
                    "financial_impact": report["financial_impact_summary"],
                }

            elif tool_name == "create_finding":
                citations = tool_input.get("citations", [])
                severity_map = {
                    "critical": FindingSeverity.CRITICAL,
                    "high": FindingSeverity.HIGH,
                    "medium": FindingSeverity.MEDIUM,
                    "low": FindingSeverity.LOW,
                    "informational": FindingSeverity.INFORMATIONAL,
                }
                finding = Finding(
                    deal_room_id=self.deal_context.deal_room_id,
                    title=tool_input["title"],
                    description=tool_input["description"],
                    category=RedFlagCategory(tool_input["category"]),
                    severity=severity_map.get(
                        tool_input["severity"].lower(), FindingSeverity.MEDIUM
                    ),
                    status=FindingStatus.DRAFT,
                    current_version=1,
                    citations=citations,
                    financial_impact_low=tool_input.get("financial_impact_low"),
                    financial_impact_high=tool_input.get("financial_impact_high"),
                    recommended_action=tool_input.get("recommended_action"),
                    created_by="agent",
                )
                self.db.add(finding)
                await self.db.commit()
                await self.db.refresh(finding)
                return {
                    "finding_id": finding.id,
                    "status": "created",
                    "title": finding.title,
                }

            elif tool_name == "update_finding_status":
                finding = await self.db.get(Finding, tool_input["finding_id"])
                if not finding:
                    return {"error": f"Finding {tool_input['finding_id']} not found."}

                if tool_input.get("title"):
                    finding.title = tool_input["title"]
                if tool_input.get("description"):
                    finding.description = tool_input["description"]
                if tool_input.get("severity"):
                    severity_map = {
                        "critical": FindingSeverity.CRITICAL,
                        "high": FindingSeverity.HIGH,
                        "medium": FindingSeverity.MEDIUM,
                        "low": FindingSeverity.LOW,
                    }
                    finding.severity = severity_map.get(
                        tool_input["severity"].lower(), finding.severity
                    )
                if tool_input.get("citations"):
                    finding.citations = tool_input["citations"]
                if tool_input.get("recommended_action"):
                    finding.recommended_action = tool_input["recommended_action"]

                finding.current_version += 1
                await self.db.commit()

                if tool_input.get("submit_for_review"):
                    await self.review_service.submit_for_review(
                        finding.id, submitted_by="agent"
                    )

                return {
                    "finding_id": finding.id,
                    "status": finding.status.value,
                    "version": finding.current_version,
                }

            else:
                return {"error": f"Unknown tool: {tool_name}"}

        except Exception as e:
            logger.error("tool_execution_failed", tool=tool_name, error=str(e))
            return {"error": str(e)}
