"""Application configuration with environment variable support."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional


@dataclass(frozen=True)
class AWSConfig:
    """AWS / Bedrock configuration."""

    region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = 0.3
    access_key_id: Optional[str] = None
    secret_access_key: Optional[str] = None
    session_token: Optional[str] = None


@dataclass(frozen=True)
class DatabaseConfig:
    """PostgreSQL connection configuration."""

    host: str = "localhost"
    port: int = 5432
    user: str = "customer360"
    password: str = "customer360pass"
    name: str = "customer360db"

    @property
    def async_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.name}"
        )

    @property
    def sync_url(self) -> str:
        return (
            f"postgresql://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.name}"
        )


@dataclass(frozen=True)
class AuthConfig:
    """JWT and RBAC configuration."""

    secret_key: str = "change-me-in-production-use-a-real-secret"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7

    ROLES: tuple = (
        "admin",
        "crm_director",
        "marketing_manager",
        "analyst",
        "campaign_manager",
    )

    ROLE_PERMISSIONS: dict = field(default_factory=lambda: {
        "admin": {
            "customers": ["read", "write", "delete"],
            "segments": ["read", "write", "delete"],
            "predictions": ["read", "write"],
            "campaigns": ["read", "write", "delete"],
            "audit": ["read"],
            "settings": ["read", "write"],
        },
        "crm_director": {
            "customers": ["read", "write"],
            "segments": ["read", "write"],
            "predictions": ["read", "write"],
            "campaigns": ["read", "write"],
            "audit": ["read"],
        },
        "marketing_manager": {
            "customers": ["read"],
            "segments": ["read", "write"],
            "predictions": ["read"],
            "campaigns": ["read", "write"],
            "audit": ["read"],
        },
        "analyst": {
            "customers": ["read"],
            "segments": ["read"],
            "predictions": ["read", "write"],
            "campaigns": ["read"],
            "audit": ["read"],
        },
        "campaign_manager": {
            "customers": ["read"],
            "segments": ["read"],
            "predictions": ["read"],
            "campaigns": ["read", "write"],
            "audit": ["read"],
        },
    })


@dataclass(frozen=True)
class AppConfig:
    """Root application configuration."""

    app_name: str = "Customer 360 AI Agent"
    debug: bool = False
    cors_origins: list = field(default_factory=lambda: [
        "http://localhost:5173",
        "http://localhost:3000",
    ])
    aws: AWSConfig = field(default_factory=AWSConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Build configuration from environment variables with fallback defaults."""
    return AppConfig(
        app_name=os.getenv("APP_NAME", "Customer 360 AI Agent"),
        debug=os.getenv("DEBUG", "false").lower() == "true",
        cors_origins=os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://localhost:3000"
        ).split(","),
        aws=AWSConfig(
            region=os.getenv("AWS_REGION", "us-east-1"),
            bedrock_model_id=os.getenv(
                "BEDROCK_MODEL_ID",
                "anthropic.claude-3-sonnet-20240229-v1:0",
            ),
            bedrock_max_tokens=int(os.getenv("BEDROCK_MAX_TOKENS", "4096")),
            bedrock_temperature=float(os.getenv("BEDROCK_TEMPERATURE", "0.3")),
            access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            session_token=os.getenv("AWS_SESSION_TOKEN"),
        ),
        database=DatabaseConfig(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5432")),
            user=os.getenv("DB_USER", "customer360"),
            password=os.getenv("DB_PASSWORD", "customer360pass"),
            name=os.getenv("DB_NAME", "customer360db"),
        ),
        auth=AuthConfig(
            secret_key=os.getenv(
                "JWT_SECRET_KEY",
                "change-me-in-production-use-a-real-secret",
            ),
            algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
            access_token_expire_minutes=int(
                os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60")
            ),
            refresh_token_expire_days=int(
                os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "7")
            ),
        ),
    )
