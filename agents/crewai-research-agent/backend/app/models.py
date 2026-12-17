"""SQLAlchemy async models for research projects, reports, sources, agent logs, and audit."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

import enum


class ProjectStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class CrewType(str, enum.Enum):
    MARKET_RESEARCH = "market_research"
    COMPETITIVE_INTEL = "competitive_intel"
    STRATEGY = "strategy"
    DUE_DILIGENCE = "due_diligence"


class ExecutionStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class UserRole(str, enum.Enum):
    RESEARCHER = "researcher"
    ANALYST = "analyst"
    STRATEGIST = "strategist"
    EXECUTIVE = "executive"
    ADMIN = "admin"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _uuid() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole), default=UserRole.RESEARCHER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    projects: Mapped[list["ResearchProject"]] = relationship(back_populates="owner")


class ResearchProject(Base):
    __tablename__ = "research_projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    industry: Mapped[str] = mapped_column(String(255), nullable=False)
    market: Mapped[str] = mapped_column(String(255), nullable=False)
    target_company: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[ProjectStatus] = mapped_column(SAEnum(ProjectStatus), default=ProjectStatus.DRAFT)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    owner: Mapped["User"] = relationship(back_populates="projects")
    crew_executions: Mapped[list["CrewExecution"]] = relationship(back_populates="project")
    reports: Mapped[list["Report"]] = relationship(back_populates="project")


class CrewExecution(Base):
    __tablename__ = "crew_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("research_projects.id"), nullable=False)
    crew_type: Mapped[CrewType] = mapped_column(SAEnum(CrewType), nullable=False)
    process_type: Mapped[str] = mapped_column(String(50), default="sequential")
    status: Mapped[ExecutionStatus] = mapped_column(SAEnum(ExecutionStatus), default=ExecutionStatus.PENDING)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    execution_time_seconds: Mapped[Optional[float]] = mapped_column(Float)
    total_tokens_used: Mapped[Optional[int]] = mapped_column(Integer)
    result_summary: Mapped[Optional[str]] = mapped_column(Text)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    crew_config: Mapped[Optional[str]] = mapped_column(Text)  # JSON config snapshot
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    project: Mapped["ResearchProject"] = relationship(back_populates="crew_executions")
    agent_logs: Mapped[list["AgentLog"]] = relationship(back_populates="execution")
    sources: Mapped[list["Source"]] = relationship(back_populates="execution")


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    execution_id: Mapped[str] = mapped_column(ForeignKey("crew_executions.id"), nullable=False)
    agent_role: Mapped[str] = mapped_column(String(255), nullable=False)
    task_description: Mapped[str] = mapped_column(Text, nullable=False)
    output: Mapped[Optional[str]] = mapped_column(Text)
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer)
    execution_time_seconds: Mapped[Optional[float]] = mapped_column(Float)
    tool_calls: Mapped[Optional[str]] = mapped_column(Text)  # JSON list of tool invocations
    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    execution: Mapped["CrewExecution"] = relationship(back_populates="agent_logs")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("research_projects.id"), nullable=False)
    execution_id: Mapped[Optional[str]] = mapped_column(ForeignKey("crew_executions.id"))
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    report_type: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    executive_summary: Mapped[Optional[str]] = mapped_column(Text)
    format: Mapped[str] = mapped_column(String(20), default="markdown")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    project: Mapped["ResearchProject"] = relationship(back_populates="reports")
    sources: Mapped[list["Source"]] = relationship(back_populates="report")


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    execution_id: Mapped[Optional[str]] = mapped_column(ForeignKey("crew_executions.id"))
    report_id: Mapped[Optional[str]] = mapped_column(ForeignKey("reports.id"))
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[Optional[str]] = mapped_column(String(2000))
    source_type: Mapped[str] = mapped_column(String(100), nullable=False)  # web, sec_filing, patent, news, etc.
    snippet: Mapped[Optional[str]] = mapped_column(Text)
    credibility_score: Mapped[Optional[float]] = mapped_column(Float)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    execution: Mapped[Optional["CrewExecution"]] = relationship(back_populates="sources")
    report: Mapped[Optional["Report"]] = relationship(back_populates="sources")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(36))
    details: Mapped[Optional[str]] = mapped_column(Text)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
