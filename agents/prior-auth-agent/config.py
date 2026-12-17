"""
Prior Authorization Agent — Application Configuration
Pydantic Settings with environment variable loading.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "Prior Authorization Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"
    log_level: str = "INFO"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "postgresql+asyncpg://priorauth:pa_secret@localhost:5432/prior_auth"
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

    # FHIR Server
    fhir_base_url: str = "https://fhir.example.com/r4"
    fhir_api_key: Optional[str] = None

    # X12 EDI
    x12_receiver_id: str = "PAYERID"
    x12_sender_id: str = "PROVIDERID"
    x12_endpoint_url: str = "https://edi.example.com/278"
    x12_api_key: Optional[str] = None

    # Clinical Thresholds
    medical_necessity_confidence_threshold: float = Field(
        default=0.80,
        description="Minimum confidence score (0-1) for medical necessity approval",
    )
    step_therapy_strict: bool = Field(
        default=True,
        description="Require documented failure of all step-therapy drugs",
    )
    auto_approve_score_threshold: int = Field(
        default=90,
        description="Medical necessity score at or above which auto-approval is recommended",
    )
    auto_deny_score_threshold: int = Field(
        default=30,
        description="Medical necessity score at or below which denial is likely",
    )

    # Turnaround SLAs (in hours)
    urgent_sla_hours: int = Field(
        default=24,
        description="Maximum turnaround for urgent/expedited prior auth requests",
    )
    standard_sla_hours: int = Field(
        default=336,  # 14 days
        description="Maximum turnaround for standard prior auth requests",
    )
    retrospective_sla_hours: int = Field(
        default=720,  # 30 days
        description="Maximum turnaround for retrospective prior auth requests",
    )

    # Supported Payers
    supported_payers: list[str] = Field(
        default=[
            "unitedhealth",
            "aetna",
            "cigna",
            "bluecross",
            "humana",
            "anthem",
            "kaiser",
            "molina",
        ],
        description="Payer IDs for which rules are available",
    )

    # MCP Server
    mcp_server_url: str = "http://localhost:3001"
    mcp_bearer_token: Optional[str] = None

    # Audit
    audit_hash_algorithm: str = "sha256"
    audit_retention_days: int = 2555  # ~7 years for HIPAA

    # External API Keys (mock in dev)
    interqual_api_key: Optional[str] = None
    cms_ncd_api_key: Optional[str] = None
    pubmed_api_key: Optional[str] = None
    drug_formulary_api_key: Optional[str] = None

    model_config = {"env_file": ".env", "env_prefix": "PA_", "case_sensitive": False}


settings = Settings()
