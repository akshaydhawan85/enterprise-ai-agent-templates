"""Application configuration via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration – loaded from env vars / .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="CRA_", case_sensitive=False)

    # --- App ---
    app_name: str = "Contract Review Agent"
    debug: bool = False
    environment: Literal["local", "dev", "staging", "prod"] = "local"
    log_level: str = "INFO"

    # --- Database ---
    database_url: str = "postgresql+asyncpg://cra:cra@localhost:5432/contract_review"
    db_pool_size: int = 20
    db_max_overflow: int = 10

    # --- AWS Bedrock ---
    aws_region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = 0.1

    # --- Auth / JWT ---
    jwt_secret: str = "CHANGE-ME-in-production-use-secrets-manager"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 60

    # --- File Storage ---
    upload_dir: str = "/tmp/cra_uploads"
    max_upload_mb: int = 50

    # --- Redis (caching / rate-limit) ---
    redis_url: str = "redis://localhost:6379/0"

    # --- MCP Server ---
    mcp_host: str = "0.0.0.0"
    mcp_port: int = 8001

    # --- Playbook defaults ---
    default_liability_cap_multiple: float = 2.0
    default_indemnity_mutual: bool = True
    default_term_max_years: int = 3
    default_auto_renewal_notice_days: int = 90
    default_non_compete_max_years: int = 1

    # --- Market benchmark thresholds ---
    market_deviation_warning_pct: float = 20.0
    market_deviation_critical_pct: float = 50.0


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
