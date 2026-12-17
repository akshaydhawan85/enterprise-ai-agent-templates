"""
FastAPI application for the Clinical Trial Patient Matching Agent.

Endpoints:
- POST /match             — Submit a patient for trial matching
- GET  /matches/{id}      — Get match results by ID
- GET  /trials/search     — Search clinical trials
- POST /irb-review        — Submit a match for IRB approval
- GET  /audit-log         — Query HIPAA audit log
- GET  /health            — Health check

HIPAA middleware:
- Strips PHI from all log output
- Prevents PHI in error responses
- Adds security headers
- Logs all access for audit
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

import redis.asyncio as redis
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from agent.orchestrator import AgentOrchestrator
from auth.rbac import get_current_user, require_permission, require_role
from config import get_settings
from integrations.clinical_trials import ClinicalTrialsClient
from integrations.fhir_client import FHIRClient
from models.schemas import (
    AuditAction,
    AuditLogResponse,
    HealthResponse,
    IRBDecision,
    IRBSubmission,
    IRBSubmissionRequest,
    IRBSubmissionResponse,
    Match,
    MatchRequest,
    MatchResponse,
    MatchStatus,
    Role,
    Trial,
    TrialPhase,
    TrialSearchResponse,
    TrialStatus,
    UserContext,
)
from phi.anonymizer import PHIAnonymizer
from phi.audit import AuditLogger
from phi.consent import ConsentManager

logger = logging.getLogger(__name__)

# ── PHI patterns to strip from logs and error responses ─────────────────
_PHI_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),                      # SSN
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),  # Email
    re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),  # Phone
    re.compile(r"\b(?:MRN|MR#?)[:\s]*[A-Z0-9\-]{4,20}\b", re.IGNORECASE),  # MRN
    re.compile(r"\b\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}\b"),        # Dates
]


def _strip_phi(text: str) -> str:
    """Remove potential PHI from a string."""
    result = text
    for pattern in _PHI_PATTERNS:
        result = pattern.sub("[REDACTED]", result)
    return result


# ── HIPAA Middleware ────────────────────────────────────────────────────

class HIPAAMiddleware(BaseHTTPMiddleware):
    """
    Middleware that enforces HIPAA-compliant request/response handling:
    - Strips PHI from error responses
    - Adds security headers
    - Logs all requests for audit trail
    - Prevents PHI from appearing in logs
    """

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        request_id = str(uuid.uuid4())[:8]
        start_time = time.monotonic()

        # Sanitized logging — no PHI in access logs.
        logger.info(
            "request_id=%s method=%s path=%s client=%s",
            request_id,
            request.method,
            request.url.path,
            request.client.host if request.client else "unknown",
        )

        try:
            response = await call_next(request)
        except Exception as exc:
            # Strip PHI from exception messages.
            safe_message = _strip_phi(str(exc))
            logger.error("request_id=%s error=%s", request_id, safe_message)
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"detail": "An internal error occurred. Check audit logs."},
            )

        elapsed = time.monotonic() - start_time

        # Add security headers.
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"

        logger.info(
            "request_id=%s status=%d elapsed=%.3fs",
            request_id,
            response.status_code,
            elapsed,
        )

        return response


# ── Application state ──────────────────────────────────────────────────

class AppState:
    """Holds shared application resources."""

    def __init__(self) -> None:
        self.fhir_client: FHIRClient | None = None
        self.trials_client: ClinicalTrialsClient | None = None
        self.anonymizer: PHIAnonymizer | None = None
        self.audit_logger: AuditLogger | None = None
        self.consent_manager: ConsentManager | None = None
        self.orchestrator: AgentOrchestrator | None = None
        self.redis_client: redis.Redis | None = None
        # In-memory store for matches (use DB in production).
        self.match_store: dict[str, MatchResponse] = {}
        self.irb_store: dict[str, IRBSubmission] = {}


app_state = AppState()


# ── Lifespan ───────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    settings = get_settings()

    # Initialize Redis.
    try:
        app_state.redis_client = redis.from_url(
            settings.REDIS_URL, decode_responses=False
        )
        await app_state.redis_client.ping()
        logger.info("Redis connected.")
    except Exception:
        logger.warning("Redis unavailable — using in-memory token store.")
        app_state.redis_client = None

    # Initialize services.
    app_state.fhir_client = FHIRClient()
    app_state.trials_client = ClinicalTrialsClient()
    app_state.anonymizer = PHIAnonymizer(redis_client=app_state.redis_client)
    app_state.audit_logger = AuditLogger()
    app_state.consent_manager = ConsentManager()

    try:
        await app_state.audit_logger.initialize()
    except Exception:
        logger.warning("Audit logger DB initialization failed — will retry on first write.")

    try:
        await app_state.consent_manager.initialize()
    except Exception:
        logger.warning("Consent manager DB initialization failed — will retry on first write.")

    app_state.orchestrator = AgentOrchestrator(
        fhir_client=app_state.fhir_client,
        trials_client=app_state.trials_client,
        anonymizer=app_state.anonymizer,
        audit_logger=app_state.audit_logger,
        consent_manager=app_state.consent_manager,
    )

    logger.info("Clinical Trial Agent started.")
    yield

    # Shutdown.
    if app_state.fhir_client:
        await app_state.fhir_client.close()
    if app_state.trials_client:
        await app_state.trials_client.close()
    if app_state.redis_client:
        await app_state.redis_client.aclose()

    logger.info("Clinical Trial Agent shut down.")


# ── FastAPI app ────────────────────────────────────────────────────────

settings = get_settings()

app = FastAPI(
    title="Clinical Trial Patient Matching Agent",
    description=(
        "HIPAA-compliant agent that matches patients from EHR systems to "
        "open clinical trials, respecting PHI anonymization, consent, "
        "IRB approval gates, and data residency."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,  # Disable Swagger in production
    redoc_url=None,
)

# Middleware.
app.add_middleware(HIPAAMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


# ── Endpoints ──────────────────────────────────────────────────────────

@app.post("/match", response_model=MatchResponse, status_code=status.HTTP_202_ACCEPTED)
@require_permission("match", "create")
async def submit_match(
    request: MatchRequest,
    user: UserContext = Depends(get_current_user),
) -> MatchResponse:
    """
    Submit a patient for clinical trial matching.

    Requires role: PI or CRC.
    The patient must have consented to research use of their data.
    All processing uses de-identified data only.
    """
    if not app_state.orchestrator:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Agent not initialized.",
        )

    result = await app_state.orchestrator.run_match(request, user)

    # Store result for retrieval.
    app_state.match_store[result.match_id] = result

    return result


@app.get("/matches/{match_id}", response_model=MatchResponse)
@require_permission("match", "view")
async def get_match(
    match_id: str,
    user: UserContext = Depends(get_current_user),
) -> MatchResponse:
    """
    Retrieve match results by ID.

    PI and CRC see full details. Sponsors see de-identified aggregates only.
    """
    result = app_state.match_store.get(match_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found.",
        )

    # Audit the access.
    if app_state.audit_logger:
        await app_state.audit_logger.log(
            user_id=user.user_id,
            user_role=user.role,
            action=AuditAction.VIEW,
            resource_type="Match",
            resource_id=match_id,
            patient_id=result.patient_token,
            justification=f"Viewing match results",
            ip_address=user.ip_address,
            session_id=user.session_id,
        )

    # Sponsors only see aggregate data.
    if user.role == Role.SPONSOR:
        return MatchResponse(
            match_id=result.match_id,
            patient_token="[REDACTED]",
            status=result.status,
            matches=[
                Match(
                    match_id=m.match_id,
                    patient_token="[REDACTED]",
                    nct_id=m.nct_id,
                    trial_title=m.trial_title,
                    overall_score=m.overall_score,
                    status=m.status,
                    # No per-criterion details for sponsors.
                    inclusion_scores=[],
                    exclusion_scores=[],
                    recommendation="Details restricted. Contact PI for full report.",
                )
                for m in result.matches
            ],
            message="Aggregate view — individual patient details restricted.",
        )

    return result


@app.get("/trials/search", response_model=TrialSearchResponse)
@require_permission("trial", "search")
async def search_trials(
    condition: str | None = Query(None, description="Medical condition"),
    intervention: str | None = Query(None, description="Drug or intervention"),
    status_filter: TrialStatus | None = Query(
        TrialStatus.RECRUITING, alias="status", description="Trial status"
    ),
    location_state: str | None = Query(None, description="US state"),
    phase: TrialPhase | None = Query(None, description="Trial phase"),
    page_size: int = Query(20, ge=1, le=100),
    page_token: str | None = Query(None, description="Pagination token"),
    user: UserContext = Depends(get_current_user),
) -> TrialSearchResponse:
    """
    Search ClinicalTrials.gov for open trials.

    Accessible to all roles. No PHI is involved in trial search.
    """
    if not app_state.trials_client:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Clinical trials client not initialized.",
        )

    trials, total_count, next_token = await app_state.trials_client.search_studies(
        condition=condition,
        intervention=intervention,
        status=status_filter,
        location_state=location_state,
        phase=phase,
        page_size=page_size,
        page_token=page_token,
    )

    # Audit the search.
    if app_state.audit_logger:
        await app_state.audit_logger.log(
            user_id=user.user_id,
            user_role=user.role,
            action=AuditAction.VIEW,
            resource_type="Trial",
            resource_id="search",
            justification=f"Trial search: condition={condition}, intervention={intervention}",
            ip_address=user.ip_address,
            session_id=user.session_id,
        )

    return TrialSearchResponse(
        trials=trials,
        total_count=total_count,
        next_page_token=next_token,
    )


@app.post("/irb-review", response_model=IRBSubmissionResponse, status_code=status.HTTP_201_CREATED)
@require_permission("irb", "submit")
async def submit_irb_review(
    request: IRBSubmissionRequest,
    user: UserContext = Depends(get_current_user),
) -> IRBSubmissionResponse:
    """
    Submit a patient-trial match for IRB committee review.

    Requires role: PI or CRC.
    """
    submission = IRBSubmission(
        match_id=request.match_id,
        patient_token=request.patient_token,
        nct_id=request.nct_id,
        submitted_by=user.user_id,
        protocol_version=request.protocol_version,
        comments=request.justification,
    )

    # Store submission.
    app_state.irb_store[submission.submission_id] = submission

    # Audit.
    if app_state.audit_logger:
        await app_state.audit_logger.log(
            user_id=user.user_id,
            user_role=user.role,
            action=AuditAction.CREATE,
            resource_type="IRBSubmission",
            resource_id=submission.submission_id,
            patient_id=request.patient_token,
            justification=f"IRB submission for match {request.match_id}, trial {request.nct_id}",
            ip_address=user.ip_address,
            session_id=user.session_id,
        )

    return IRBSubmissionResponse(
        submission_id=submission.submission_id,
        status=IRBDecision.PENDING,
        message=(
            f"IRB review request submitted. Submission ID: {submission.submission_id}. "
            f"The IRB committee will review this match. "
            f"No enrollment action should be taken until IRB approval is granted."
        ),
    )


@app.get("/audit-log", response_model=AuditLogResponse)
@require_permission("audit", "view")
async def get_audit_log(
    user_id: str | None = Query(None),
    patient_id: str | None = Query(None),
    resource_type: str | None = Query(None),
    action: AuditAction | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user: UserContext = Depends(get_current_user),
) -> AuditLogResponse:
    """
    Query the HIPAA audit log.

    Accessible to PI role only. Returns immutable access records.
    """
    if not app_state.audit_logger:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Audit logger not initialized.",
        )

    result = await app_state.audit_logger.query(
        user_id=user_id,
        patient_id=patient_id,
        resource_type=resource_type,
        action=action,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )

    return result


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint. No authentication required.

    Returns service status for each dependency.
    """
    services: dict[str, str] = {}

    # Check Redis.
    if app_state.redis_client:
        try:
            await app_state.redis_client.ping()
            services["redis"] = "healthy"
        except Exception:
            services["redis"] = "unhealthy"
    else:
        services["redis"] = "not_configured"

    # Check FHIR.
    if app_state.fhir_client:
        try:
            client = await app_state.fhir_client._get_client()
            response = await client.get("/metadata")
            services["fhir"] = "healthy" if response.status_code == 200 else "degraded"
        except Exception:
            services["fhir"] = "unhealthy"
    else:
        services["fhir"] = "not_configured"

    # ClinicalTrials.gov is a public API — just report configured.
    services["clinical_trials_gov"] = (
        "configured" if app_state.trials_client else "not_configured"
    )

    # Bedrock.
    services["bedrock"] = "configured" if app_state.orchestrator else "not_configured"

    overall = "healthy" if all(
        v in ("healthy", "configured", "not_configured")
        for v in services.values()
    ) else "degraded"

    return HealthResponse(
        status=overall,
        version=settings.APP_VERSION,
        services=services,
    )


# ── Logging configuration ──────────────────────────────────────────────

def configure_logging() -> None:
    """Configure logging with PHI-safe formatting."""

    class PHISafeFormatter(logging.Formatter):
        """Log formatter that strips potential PHI from messages."""

        def format(self, record: logging.LogRecord) -> str:
            message = super().format(record)
            return _strip_phi(message)

    handler = logging.StreamHandler()
    handler.setFormatter(
        PHISafeFormatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    root_logger.handlers.clear()
    root_logger.addHandler(handler)


configure_logging()


# ── Entry point ────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
