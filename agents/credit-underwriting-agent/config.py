"""
Credit Underwriting Agent — Application Configuration
Pydantic Settings with environment variable loading.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "Credit Underwriting Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"
    log_level: str = "INFO"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "postgresql+asyncpg://credit:credit_secret@localhost:5432/credit_underwriting"
    db_pool_size: int = 20
    db_max_overflow: int = 10
    db_pool_timeout: int = 30

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_ttl: int = 3600

    # AWS Bedrock
    aws_region: str = "us-east-1"
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514"
    bedrock_max_tokens: int = 4096

    # Credit Underwriting Thresholds
    auto_approve_max_amount: float = Field(
        default=1_000_000.0,
        description="Maximum loan amount eligible for automatic approval (USD)",
    )
    vp_approval_max_amount: float = Field(
        default=10_000_000.0,
        description="Maximum loan amount requiring VP-level approval (USD)",
    )
    svp_approval_max_amount: float = Field(
        default=50_000_000.0,
        description="Maximum loan amount requiring SVP-level approval (USD)",
    )
    min_credit_score: int = Field(
        default=620,
        description="Minimum acceptable credit score for consideration",
    )
    min_dscr: float = Field(
        default=1.25,
        description="Minimum debt service coverage ratio for approval",
    )
    max_leverage_ratio: float = Field(
        default=4.0,
        description="Maximum acceptable leverage ratio (debt/equity)",
    )
    max_portfolio_concentration_pct: float = Field(
        default=25.0,
        description="Maximum portfolio concentration by industry (%)",
    )
    max_single_borrower_pct: float = Field(
        default=10.0,
        description="Maximum single borrower exposure as % of total portfolio",
    )
    stress_revenue_decline_scenarios: list[float] = Field(
        default=[-0.10, -0.20, -0.30],
        description="Revenue decline scenarios for stress testing",
    )
    stress_rate_shock_bps: list[int] = Field(
        default=[200, 400],
        description="Interest rate shock scenarios in basis points",
    )

    # Risk Rating Thresholds
    excellent_score_threshold: int = Field(
        default=85,
        description="Credit score (0-100) at or above for 'excellent' rating",
    )
    good_score_threshold: int = Field(
        default=70,
        description="Credit score (0-100) at or above for 'good' rating",
    )
    acceptable_score_threshold: int = Field(
        default=55,
        description="Credit score (0-100) at or above for 'acceptable' rating",
    )
    watchlist_score_threshold: int = Field(
        default=40,
        description="Credit score (0-100) at or above for 'watchlist' rating",
    )

    # Industry Risk Tiers
    high_risk_industries: list[str] = Field(
        default=[
            "oil_and_gas",
            "mining",
            "real_estate_speculative",
            "cryptocurrency",
            "cannabis",
            "gambling",
            "airlines",
            "hospitality",
            "retail_apparel",
        ],
        description="Industries with elevated credit risk",
    )

    # MCP Server
    mcp_server_url: str = "http://localhost:3001"
    mcp_bearer_token: Optional[str] = None

    # Audit
    audit_hash_algorithm: str = "sha256"
    audit_retention_days: int = 2555  # ~7 years per regulatory requirements

    # External API keys (mock in dev)
    experian_api_key: Optional[str] = None
    equifax_api_key: Optional[str] = None
    transunion_api_key: Optional[str] = None
    sp_capital_iq_api_key: Optional[str] = None

    model_config = {"env_file": ".env", "env_prefix": "CU_", "case_sensitive": False}


settings = Settings()
