"""
KYC/AML Agent — Application Configuration
Pydantic Settings with environment variable loading.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "KYC/AML Compliance Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"
    log_level: str = "INFO"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "postgresql+asyncpg://kyc:kyc_secret@localhost:5432/kyc_aml"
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

    # Screening Thresholds
    sanctions_match_threshold: float = Field(
        default=0.85,
        description="Minimum fuzzy match score (0-1) to flag a sanctions hit",
    )
    pep_match_threshold: float = Field(
        default=0.80,
        description="Minimum fuzzy match score (0-1) to flag a PEP hit",
    )
    adverse_media_relevance_threshold: float = Field(
        default=0.70,
        description="Minimum relevance score (0-1) for adverse media matches",
    )
    high_risk_score_threshold: int = Field(
        default=70,
        description="Risk score at or above which to auto-generate alerts",
    )
    critical_risk_score_threshold: int = Field(
        default=90,
        description="Risk score at or above which to auto-escalate",
    )
    transaction_velocity_window_hours: int = Field(
        default=24,
        description="Window in hours for transaction velocity analysis",
    )
    structuring_threshold_usd: float = Field(
        default=10000.0,
        description="USD amount threshold for structuring detection",
    )
    sar_auto_file_threshold: int = Field(
        default=95,
        description="Risk score at or above which SAR filing is recommended automatically",
    )

    # High Risk Countries (FATF grey/black list)
    high_risk_countries: list[str] = Field(
        default=[
            "IR", "KP", "MM", "SY", "YE", "AF",
            "AL", "BF", "CM", "CD", "HT", "JM",
            "JO", "ML", "MZ", "NG", "PH", "SN",
            "SS", "TZ", "TG", "TR", "UG", "VN",
        ],
        description="ISO 3166-1 alpha-2 codes for high-risk jurisdictions",
    )

    # High Risk Industries
    high_risk_industries: list[str] = Field(
        default=[
            "cryptocurrency",
            "money_service_business",
            "gambling",
            "precious_metals",
            "arms_defense",
            "shell_companies",
            "offshore_banking",
            "real_estate_luxury",
            "art_auction",
            "nonprofit_charity",
        ],
        description="Industries with elevated AML risk",
    )

    # MCP Server
    mcp_server_url: str = "http://localhost:3001"
    mcp_bearer_token: Optional[str] = None

    # Audit
    audit_hash_algorithm: str = "sha256"
    audit_retention_days: int = 2555  # ~7 years per BSA requirements

    # API Keys for external services (mock in dev)
    ofac_api_key: Optional[str] = None
    eu_sanctions_api_key: Optional[str] = None
    un_sanctions_api_key: Optional[str] = None
    world_check_api_key: Optional[str] = None
    dow_jones_api_key: Optional[str] = None

    model_config = {"env_file": ".env", "env_prefix": "KYC_", "case_sensitive": False}


settings = Settings()
