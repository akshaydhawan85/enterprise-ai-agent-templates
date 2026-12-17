"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration for the Tax Compliance Agent."""

    # ---------- Application ----------
    app_name: str = "Tax Compliance & Filing Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # ---------- Database ----------
    database_url: str = "postgresql+asyncpg://taxagent:taxagent@localhost:5432/taxagent"
    db_pool_size: int = 20
    db_max_overflow: int = 10

    # ---------- Redis ----------
    redis_url: str = "redis://localhost:6379/0"
    redis_ttl_seconds: int = 3600

    # ---------- AWS / Bedrock ----------
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514"
    bedrock_max_tokens: int = 4096

    # ---------- S3 ----------
    s3_bucket_name: str = "tax-compliance-evidence"
    s3_region: str = "us-east-1"
    s3_endpoint_url: str | None = None

    # ---------- Security ----------
    api_key_header: str = "X-API-Key"
    api_keys: list[str] = []
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 60

    # ---------- MCP Server ----------
    mcp_server_url: str = "http://localhost:3001"

    # ---------- External Integrations ----------
    erp_base_url: str = "https://erp.example.com/api/v1"
    erp_api_key: str = ""
    onesource_base_url: str = "https://api.tax.thomsonreuters.com/v1"
    onesource_api_key: str = ""

    # ---------- Filing ----------
    alert_email_from: str = "taxagent@company.com"
    alert_smtp_host: str = "smtp.company.com"
    alert_smtp_port: int = 587

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "case_sensitive": False}


@lru_cache
def get_settings() -> Settings:
    return Settings()
