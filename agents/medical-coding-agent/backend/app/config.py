"""Application configuration via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_name: str = "Medical Coding AI Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"
    environment: Literal["development", "staging", "production"] = "development"

    # Database
    database_url: str = "postgresql+asyncpg://medcoder:medcoder@localhost:5432/medcoding"
    database_echo: bool = False
    database_pool_size: int = 20
    database_max_overflow: int = 10

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_ttl: int = 3600

    # AWS Bedrock
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = 0.1

    # JWT Auth
    jwt_secret_key: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 480

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Coding Configuration
    auto_code_confidence_threshold: float = 0.85
    max_codes_per_encounter: int = 50
    enable_cdi_alerts: bool = True
    enable_compliance_checks: bool = True

    # Medicare Reimbursement
    medicare_conversion_factor: float = 33.8872  # CY 2024 CF
    default_gpci_locality: str = "0000000"  # National average


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
