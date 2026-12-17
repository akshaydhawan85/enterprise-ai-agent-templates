"""Pydantic schemas for request/response validation."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from .models import CrewType, ExecutionStatus, ProjectStatus, UserRole


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserResponse"


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str
    role: UserRole = UserRole.RESEARCHER


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    industry: str = Field(min_length=1, max_length=255)
    market: str = Field(min_length=1, max_length=255)
    target_company: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    market: Optional[str] = None
    target_company: Optional[str] = None
    status: Optional[ProjectStatus] = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    industry: str
    market: str
    target_company: Optional[str]
    status: ProjectStatus
    owner_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int


# ---------------------------------------------------------------------------
# Crews
# ---------------------------------------------------------------------------

class AgentConfig(BaseModel):
    """Override defaults for an agent in a crew run."""
    role: str
    enabled: bool = True
    custom_goal: Optional[str] = None


class CrewKickoffRequest(BaseModel):
    crew_type: CrewType
    process_type: str = "sequential"
    agent_overrides: Optional[list[AgentConfig]] = None
    parameters: Optional[dict] = None  # extra params like target_company for due diligence


class CrewExecutionResponse(BaseModel):
    id: str
    project_id: str
    crew_type: CrewType
    process_type: str
    status: ExecutionStatus
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    execution_time_seconds: Optional[float]
    total_tokens_used: Optional[int]
    result_summary: Optional[str]
    error_message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class CrewStatusResponse(BaseModel):
    execution: CrewExecutionResponse
    agent_logs: list["AgentLogResponse"]


class AgentLogResponse(BaseModel):
    id: str
    agent_role: str
    task_description: str
    output: Optional[str]
    tokens_used: Optional[int]
    execution_time_seconds: Optional[float]
    tool_calls: Optional[str]
    timestamp: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class ReportResponse(BaseModel):
    id: str
    project_id: str
    execution_id: Optional[str]
    title: str
    report_type: str
    content: str
    executive_summary: Optional[str]
    format: str
    version: int
    created_at: datetime

    class Config:
        from_attributes = True


class ReportListResponse(BaseModel):
    items: list[ReportResponse]
    total: int


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

class SourceResponse(BaseModel):
    id: str
    title: str
    url: Optional[str]
    source_type: str
    snippet: Optional[str]
    credibility_score: Optional[float]
    retrieved_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogResponse(BaseModel):
    id: str
    user_id: Optional[str]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Optional[str]
    ip_address: Optional[str]
    timestamp: datetime

    class Config:
        from_attributes = True


class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
