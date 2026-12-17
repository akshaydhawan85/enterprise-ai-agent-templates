"""Application configuration via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Pharmacovigilance AI Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://pvagent:pvagent@localhost:5432/pharmacovigilance"
    database_pool_size: int = 20
    database_max_overflow: int = 10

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
    jwt_secret_key: str = "pharmacovigilance-agent-dev-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 480

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Pharmacovigilance
    expedited_report_days: int = 15
    periodic_report_days: int = 90
    signal_prr_threshold: float = 2.0
    signal_chi_squared_threshold: float = 4.0
    signal_min_case_count: int = 3
    signal_ror_ci_lower_threshold: float = 1.0
    signal_ic025_threshold: float = 0.0
    signal_eb05_threshold: float = 2.0

    # MedDRA
    meddra_version: str = "26.1"

    # PubMed API
    pubmed_api_key: str = ""
    pubmed_base_url: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

    # MCP Server
    mcp_server_host: str = "0.0.0.0"
    mcp_server_port: int = 8001


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
