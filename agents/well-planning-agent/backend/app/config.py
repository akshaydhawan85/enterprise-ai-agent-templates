"""Application configuration using pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

    # Application
    app_name: str = "Well Planning AI Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "postgresql+asyncpg://wellplan:wellplan@localhost:5432/wellplan"
    db_pool_size: int = 20
    db_max_overflow: int = 10
    db_echo: bool = False

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # AWS Bedrock
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = 0.1

    # JWT Authentication
    jwt_secret_key: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # File Storage
    s3_bucket: str = "wellplan-documents"
    max_upload_size_mb: int = 100

    # Well Planning Defaults
    default_safety_factor_burst: float = 1.10
    default_safety_factor_collapse: float = 1.00
    default_safety_factor_tension: float = 1.60
    default_max_dogleg_severity: float = 5.0  # degrees per 100ft
    default_friction_factor_cased: float = 0.25
    default_friction_factor_open: float = 0.35
    default_contingency_percent: float = 15.0

    # Regulatory
    default_regulatory_body: str = "BSEE"  # Bureau of Safety and Environmental Enforcement


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
