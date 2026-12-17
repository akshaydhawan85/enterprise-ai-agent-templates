"""Application configuration using Pydantic settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration sourced from environment variables."""

    app_name: str = "Portfolio Rebalancing Agent"
    debug: bool = False

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/portfolio_agent"
    database_echo: bool = False

    # Auth / JWT
    secret_key: str = "change-me-in-production-use-openssl-rand-hex-32"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # AWS Bedrock
    aws_region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0"
    bedrock_max_tokens: int = 4096

    # MCP
    mcp_server_url: str = "http://localhost:8001"

    # Risk defaults
    risk_free_rate: float = 0.05  # 5% annualised
    var_confidence_95: float = 1.645
    var_confidence_99: float = 2.326

    # Rebalancing defaults
    default_drift_threshold_pct: float = 5.0
    minimum_trade_amount: float = 1000.0
    round_lot_size: int = 100

    # Tax
    short_term_tax_rate: float = 0.37
    long_term_tax_rate: float = 0.20
    annual_loss_deduction_limit: float = 3000.0
    wash_sale_window_days: int = 30

    # Compliance
    single_security_limit_pct: float = 5.0
    single_issuer_limit_pct: float = 10.0
    single_sector_limit_pct: float = 25.0

    # Redis (for caching)
    redis_url: str = "redis://localhost:6379/0"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
