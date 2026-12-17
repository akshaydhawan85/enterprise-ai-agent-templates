"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    """Immutable application settings."""

    # Database
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://gridopt:gridopt@localhost:5432/gridopt",
        )
    )

    # AWS Bedrock
    aws_region: str = field(default_factory=lambda: os.getenv("AWS_REGION", "us-east-1"))
    bedrock_model_id: str = field(
        default_factory=lambda: os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0")
    )
    bedrock_max_tokens: int = field(
        default_factory=lambda: int(os.getenv("BEDROCK_MAX_TOKENS", "4096"))
    )

    # JWT Auth
    jwt_secret: str = field(
        default_factory=lambda: os.getenv("JWT_SECRET", "dev-secret-change-in-production")
    )
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = field(
        default_factory=lambda: int(os.getenv("JWT_EXPIRY_MINUTES", "480"))
    )

    # Grid parameters
    nominal_frequency_hz: float = 60.0
    frequency_normal_band_hz: float = 0.05  # +/- 0.05 Hz
    ufls_threshold_hz: float = 59.5
    ofgt_threshold_hz: float = 60.5
    voltage_tolerance_pct: float = 5.0
    planning_reserve_margin_pct: float = 15.0
    spinning_reserve_pct: float = 10.0
    base_temperature_f: float = 65.0  # For HDD/CDD calculation

    # Demand response
    max_dr_events_per_season: int = 20
    min_hours_between_dr_events: int = 8
    dr_baseline_days: int = 5
    dr_baseline_top_n: int = 4

    # MCP Server
    mcp_host: str = field(default_factory=lambda: os.getenv("MCP_HOST", "0.0.0.0"))
    mcp_port: int = field(default_factory=lambda: int(os.getenv("MCP_PORT", "8001")))

    # API
    api_host: str = field(default_factory=lambda: os.getenv("API_HOST", "0.0.0.0"))
    api_port: int = field(default_factory=lambda: int(os.getenv("API_PORT", "8000")))
    cors_origins: list[str] = field(
        default_factory=lambda: os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    )


def get_settings() -> Settings:
    """Return singleton settings instance."""
    return Settings()
