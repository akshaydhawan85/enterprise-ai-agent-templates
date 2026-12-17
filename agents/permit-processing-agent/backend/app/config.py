"""Application configuration with environment-based settings."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class AWSConfig:
    """AWS Bedrock configuration."""
    region: str = os.getenv("AWS_REGION", "us-east-1")
    bedrock_model_id: str = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0")
    bedrock_max_tokens: int = int(os.getenv("BEDROCK_MAX_TOKENS", "4096"))
    bedrock_temperature: float = float(os.getenv("BEDROCK_TEMPERATURE", "0.1"))


@dataclass(frozen=True)
class DatabaseConfig:
    """Database configuration."""
    url: str = os.getenv("DATABASE_URL", "postgresql+asyncpg://permit:permit@localhost:5432/permit_processing")
    echo: bool = os.getenv("DATABASE_ECHO", "false").lower() == "true"
    pool_size: int = int(os.getenv("DATABASE_POOL_SIZE", "20"))
    max_overflow: int = int(os.getenv("DATABASE_MAX_OVERFLOW", "10"))


@dataclass(frozen=True)
class AuthConfig:
    """Authentication configuration."""
    secret_key: str = os.getenv("JWT_SECRET_KEY", "dev-secret-change-in-production")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    refresh_token_expire_days: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))


@dataclass(frozen=True)
class MCPConfig:
    """MCP server configuration."""
    host: str = os.getenv("MCP_HOST", "localhost")
    port: int = int(os.getenv("MCP_PORT", "8001"))


@dataclass(frozen=True)
class PermitConfig:
    """Permit processing business rules."""
    max_otc_valuation: float = float(os.getenv("MAX_OTC_VALUATION", "5000.0"))
    default_review_days: int = int(os.getenv("DEFAULT_REVIEW_DAYS", "15"))
    max_inspections_per_day: int = int(os.getenv("MAX_INSPECTIONS_PER_DAY", "10"))
    plan_check_fee_ratio: float = float(os.getenv("PLAN_CHECK_FEE_RATIO", "0.65"))
    technology_surcharge_rate: float = float(os.getenv("TECHNOLOGY_SURCHARGE_RATE", "0.04"))
    reinspection_fee: float = float(os.getenv("REINSPECTION_FEE", "75.0"))
    refund_no_review_pct: float = 0.80
    refund_in_progress_pct: float = 0.50
    refund_approved_pct: float = 0.0


@dataclass(frozen=True)
class Settings:
    """Root settings aggregator."""
    app_name: str = "Permit Processing AI Agent"
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"
    cors_origins: list[str] = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","))
    aws: AWSConfig = field(default_factory=AWSConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)
    mcp: MCPConfig = field(default_factory=MCPConfig)
    permit: PermitConfig = field(default_factory=PermitConfig)


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Return cached settings singleton."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
