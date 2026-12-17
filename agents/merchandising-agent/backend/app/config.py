"""Application configuration with environment variable support."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional


@dataclass(frozen=True)
class AWSConfig:
    """AWS Bedrock configuration."""

    region: str = "us-east-1"
    model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0"
    max_tokens: int = 4096
    temperature: float = 0.3
    access_key_id: Optional[str] = None
    secret_access_key: Optional[str] = None
    session_token: Optional[str] = None


@dataclass(frozen=True)
class DatabaseConfig:
    """Database connection configuration."""

    url: str = "postgresql+asyncpg://merch_user:merch_pass@localhost:5432/merchandising_db"
    pool_size: int = 20
    max_overflow: int = 10
    pool_recycle: int = 3600
    echo: bool = False


@dataclass(frozen=True)
class AuthConfig:
    """JWT authentication configuration."""

    secret_key: str = "merch-agent-secret-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7


@dataclass(frozen=True)
class AppConfig:
    """Root application configuration."""

    app_name: str = "Merchandising AI Agent"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"])
    aws: AWSConfig = field(default_factory=AWSConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Build configuration from environment variables with fallback defaults."""
    aws = AWSConfig(
        region=os.getenv("AWS_REGION", "us-east-1"),
        model_id=os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0"),
        max_tokens=int(os.getenv("BEDROCK_MAX_TOKENS", "4096")),
        temperature=float(os.getenv("BEDROCK_TEMPERATURE", "0.3")),
        access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        session_token=os.getenv("AWS_SESSION_TOKEN"),
    )

    database = DatabaseConfig(
        url=os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://merch_user:merch_pass@localhost:5432/merchandising_db",
        ),
        pool_size=int(os.getenv("DB_POOL_SIZE", "20")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "10")),
        pool_recycle=int(os.getenv("DB_POOL_RECYCLE", "3600")),
        echo=os.getenv("DB_ECHO", "false").lower() == "true",
    )

    auth = AuthConfig(
        secret_key=os.getenv("JWT_SECRET_KEY", "merch-agent-secret-change-in-production"),
        algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
        access_token_expire_minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "60")),
        refresh_token_expire_days=int(os.getenv("JWT_REFRESH_EXPIRE_DAYS", "7")),
    )

    cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
    cors_origins = [origin.strip() for origin in cors_raw.split(",")]

    return AppConfig(
        app_name=os.getenv("APP_NAME", "Merchandising AI Agent"),
        debug=os.getenv("DEBUG", "false").lower() == "true",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        cors_origins=cors_origins,
        aws=aws,
        database=database,
        auth=auth,
    )
