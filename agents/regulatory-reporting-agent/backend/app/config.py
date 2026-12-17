"""Application configuration for Regulatory Reporting Agent."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Settings:
    """Central configuration loaded from environment variables."""

    # Application
    app_name: str = "Regulatory Reporting AI Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"

    # Database
    database_url: str = "postgresql+asyncpg://regagent:regagent@localhost:5432/regulatory_reporting"
    database_echo: bool = False
    database_pool_size: int = 20
    database_max_overflow: int = 10

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # JWT / Auth
    jwt_secret_key: str = "change-me-in-production-regulatory-agent-secret"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480
    jwt_refresh_token_expire_days: int = 30

    # AWS Bedrock
    aws_region: str = "us-east-1"
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    bedrock_model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = 0.2

    # Regulatory Filing
    ffiec_cdr_base_url: str = "https://cdr.ffiec.gov/api/v1"
    fed_reserve_base_url: str = "https://reportingapi.federalreserve.gov/v1"
    filing_xbrl_taxonomy_version: str = "2024"
    filing_timeout_seconds: int = 120

    # Regulatory thresholds
    cet1_minimum_pct: float = 4.5
    tier1_minimum_pct: float = 6.0
    total_capital_minimum_pct: float = 8.0
    leverage_ratio_minimum_pct: float = 3.0
    gsib_leverage_minimum_pct: float = 5.0
    capital_conservation_buffer_pct: float = 2.5
    lcr_minimum_pct: float = 100.0
    nsfr_minimum_pct: float = 100.0

    # Validation
    trend_variance_threshold_pct: float = 10.0
    nim_range_low: float = 1.0
    nim_range_high: float = 5.0
    efficiency_ratio_low: float = 40.0
    efficiency_ratio_high: float = 90.0

    # MCP Server
    mcp_server_host: str = "0.0.0.0"
    mcp_server_port: int = 8001

    # Calendar
    reminder_days_before_deadline: list[int] = field(default_factory=lambda: [30, 14, 7, 3, 1])
    business_day_calendar: str = "US"

    @classmethod
    def from_env(cls) -> "Settings":
        """Create settings from environment variables."""
        kwargs: dict = {}
        for fld_name in cls.__dataclass_fields__:
            env_key = fld_name.upper()
            env_val = os.getenv(env_key)
            if env_val is not None:
                fld = cls.__dataclass_fields__[fld_name]
                if fld.type == "bool":
                    kwargs[fld_name] = env_val.lower() in ("true", "1", "yes")
                elif fld.type == "int":
                    kwargs[fld_name] = int(env_val)
                elif fld.type == "float":
                    kwargs[fld_name] = float(env_val)
                else:
                    kwargs[fld_name] = env_val
        return cls(**kwargs)


settings = Settings.from_env()
