"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class Settings:
    """Immutable application settings."""

    # Database
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://grant_review:grant_review@localhost:5432/grant_review",
    )

    # AWS Bedrock
    aws_region: str = os.getenv("AWS_REGION", "us-east-1")
    bedrock_model_id: str = os.getenv(
        "BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0"
    )
    bedrock_max_tokens: int = int(os.getenv("BEDROCK_MAX_TOKENS", "4096"))
    bedrock_temperature: float = float(os.getenv("BEDROCK_TEMPERATURE", "0.1"))

    # JWT auth
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me-in-production")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_expiry_minutes: int = int(os.getenv("JWT_EXPIRY_MINUTES", "480"))

    # CORS
    cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:5173")

    # Application
    app_name: str = "Grant Review AI Agent"
    app_version: str = "1.0.0"
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    environment: str = os.getenv("ENVIRONMENT", "development")

    # MCP Server
    mcp_host: str = os.getenv("MCP_HOST", "localhost")
    mcp_port: int = int(os.getenv("MCP_PORT", "3001"))

    # Grant program defaults
    default_scoring_weights: dict = field(default_factory=lambda: {
        "merit_significance": 0.25,
        "approach_methodology": 0.30,
        "organizational_capacity": 0.20,
        "budget_justification": 0.15,
        "evaluation_plan": 0.10,
    })

    # Compliance thresholds
    single_audit_threshold: float = 750_000.00
    micro_purchase_threshold: float = 10_000.00
    simplified_acquisition_threshold: float = 250_000.00
    equipment_threshold: float = 5_000.00
    de_minimis_indirect_rate: float = 0.10
    nih_salary_cap: float = 221_900.00
    records_retention_years: int = 3
    closeout_days: int = 120

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


settings = Settings()
