"""Application configuration via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = {"env_prefix": "EDISCOVERY_", "env_file": ".env", "extra": "ignore"}

    # Application
    app_name: str = "eDiscovery AI Agent"
    app_version: str = "1.0.0"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://ediscovery:ediscovery@localhost:5432/ediscovery"
    database_echo: bool = False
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

    # JWT
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 480

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Document Processing
    max_upload_size_mb: int = 500
    supported_extensions: list[str] = [
        ".pdf", ".docx", ".xlsx", ".pptx", ".msg", ".eml",
        ".pst", ".mbox", ".txt", ".csv", ".html", ".json",
    ]
    near_dedup_threshold: float = 0.85
    minhash_num_perm: int = 128

    # TAR
    tar_default_recall_target: float = 0.80
    tar_control_set_size: int = 300
    tar_batch_size: int = 50
    tar_seed_set_min: int = 20
    tar_marginal_precision_threshold: float = 0.01

    # Production
    default_bates_prefix: str = "PROD"
    bates_number_digits: int = 7

    # Audit
    audit_hash_algorithm: str = "sha256"

    # MCP Server
    mcp_host: str = "0.0.0.0"
    mcp_port: int = 8001


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
