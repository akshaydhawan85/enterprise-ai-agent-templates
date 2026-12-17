"""
Application configuration — loads from environment with sensible defaults.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


@dataclass(frozen=True)
class DatabaseConfig:
    url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://claims_user:claims_pass@localhost:5432/claims_db",
    )
    pool_size: int = int(os.getenv("DATABASE_POOL_SIZE", "20"))
    max_overflow: int = int(os.getenv("DATABASE_MAX_OVERFLOW", "10"))
    echo: bool = os.getenv("DATABASE_ECHO", "false").lower() == "true"


@dataclass(frozen=True)
class BedrockConfig:
    region: str = os.getenv("AWS_REGION", "us-east-1")
    model_id: str = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-sonnet-4-20250514")
    max_tokens: int = int(os.getenv("BEDROCK_MAX_TOKENS", "4096"))
    temperature: float = float(os.getenv("BEDROCK_TEMPERATURE", "0.1"))
    max_rounds: int = int(os.getenv("BEDROCK_MAX_ROUNDS", "8"))


@dataclass(frozen=True)
class StorageConfig:
    s3_bucket: str = os.getenv("S3_BUCKET", "claims-documents")
    s3_prefix: str = os.getenv("S3_PREFIX", "uploads/")
    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))


@dataclass(frozen=True)
class AuthConfig:
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me-in-production")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_expiration_hours: int = int(os.getenv("JWT_EXPIRATION_HOURS", "8"))


@dataclass(frozen=True)
class FraudConfig:
    score_threshold: float = float(os.getenv("FRAUD_SCORE_THRESHOLD", "0.7"))
    auto_refer_threshold: float = float(os.getenv("FRAUD_AUTO_REFER_THRESHOLD", "0.85"))


@dataclass(frozen=True)
class ReserveConfig:
    confidence_level: float = float(os.getenv("RESERVE_CONFIDENCE_LEVEL", "0.80"))
    loss_development_factor: float = float(os.getenv("LOSS_DEVELOPMENT_FACTOR", "1.15"))


@dataclass(frozen=True)
class ComplianceConfig:
    default_state: str = os.getenv("DEFAULT_STATE", "CA")
    prompt_pay_days: int = int(os.getenv("PROMPT_PAY_DAYS", "30"))
    bad_faith_warning_days: int = int(os.getenv("BAD_FAITH_WARNING_DAYS", "15"))


@dataclass(frozen=True)
class ExternalServicesConfig:
    policy_service_url: str = os.getenv("POLICY_SERVICE_URL", "http://localhost:8001")
    medical_code_service_url: str = os.getenv("MEDICAL_CODE_SERVICE_URL", "http://localhost:8002")
    payment_gateway_url: str = os.getenv("PAYMENT_GATEWAY_URL", "http://localhost:8003")


@dataclass(frozen=True)
class McpConfig:
    port: int = int(os.getenv("MCP_SERVER_PORT", "3001"))
    auth_token: str = os.getenv("MCP_AUTH_TOKEN", "mcp-secret-token")


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "insurance-claims-agent")
    app_env: str = os.getenv("APP_ENV", "development")
    app_port: int = int(os.getenv("APP_PORT", "8000"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    bedrock: BedrockConfig = field(default_factory=BedrockConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)
    fraud: FraudConfig = field(default_factory=FraudConfig)
    reserve: ReserveConfig = field(default_factory=ReserveConfig)
    compliance: ComplianceConfig = field(default_factory=ComplianceConfig)
    external: ExternalServicesConfig = field(default_factory=ExternalServicesConfig)
    mcp: McpConfig = field(default_factory=McpConfig)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Singleton settings instance."""
    return Settings()
