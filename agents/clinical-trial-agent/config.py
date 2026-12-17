"""
Application configuration for Clinical Trial Patient Matching Agent.

Loads settings from environment variables with sensible defaults for local development.
All PHI-related services require explicit configuration in production.
"""

from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ─────────────────────────────────────────────────────
    APP_NAME: str = "clinical-trial-agent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"  # development | staging | production

    # ── FastAPI ──────────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000"]

    # ── Database (PostgreSQL) ────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://clinical:clinical@localhost:5432/clinical_trials"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_ECHO: bool = False

    # ── Redis ────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_TTL_SECONDS: int = 3600

    # ── AWS / Bedrock ────────────────────────────────────────────────────
    AWS_REGION: str = "us-east-1"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    BEDROCK_MODEL_ID: str = "anthropic.claude-sonnet-4-20250514"
    BEDROCK_MAX_TOKENS: int = 4096
    BEDROCK_TEMPERATURE: float = 0.1  # low temperature for clinical accuracy

    # ── S3 ───────────────────────────────────────────────────────────────
    S3_BUCKET_NAME: str = "clinical-trial-agent-data"
    S3_AUDIT_PREFIX: str = "audit-logs/"
    S3_PHI_PREFIX: str = "phi-data/"

    # ── KMS ──────────────────────────────────────────────────────────────
    KMS_KEY_ARN: str = ""

    # ── FHIR Server ─────────────────────────────────────────────────────
    FHIR_SERVER_URL: str = "http://localhost:8080/fhir"
    FHIR_AUTH_TOKEN: str = ""
    FHIR_TIMEOUT_SECONDS: int = 30
    FHIR_DEFAULT_PAGE_SIZE: int = 50

    # ── ClinicalTrials.gov API ──────────────────────────────────────────
    CLINICAL_TRIALS_API_URL: str = "https://clinicaltrials.gov/api/v2/studies"
    CLINICAL_TRIALS_TIMEOUT_SECONDS: int = 30
    CLINICAL_TRIALS_DEFAULT_PAGE_SIZE: int = 20

    # ── MCP Server ──────────────────────────────────────────────────────
    MCP_SERVER_URL: str = "http://localhost:3001"
    MCP_SERVER_PORT: int = 3001

    # ── HIPAA / Compliance ──────────────────────────────────────────────
    AUDIT_RETENTION_YEARS: int = 6
    PHI_ENCRYPTION_AT_REST: bool = True
    CONSENT_CHECK_ENABLED: bool = True
    MAX_AGENT_ROUNDS: int = 6

    # ── Authentication ──────────────────────────────────────────────────
    JWT_SECRET: str = "CHANGE-ME-IN-PRODUCTION"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 60


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
