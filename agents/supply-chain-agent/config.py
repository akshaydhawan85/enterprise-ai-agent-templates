"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """Central settings — every value has an env-var override."""

    # ── App ──────────────────────────────────────────────────────────
    app_name: str = "Supply Chain Control Tower"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # ── FastAPI / Uvicorn ────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 4

    # ── PostgreSQL ───────────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/supply_chain"
    db_pool_size: int = 20
    db_max_overflow: int = 10

    # ── Redis ────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_ttl: int = 300  # seconds

    # ── Kafka ────────────────────────────────────────────────────────
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_consumer_group: str = "supply-chain-agent"
    kafka_topics_events: str = "supply-chain-events"
    kafka_topics_alerts: str = "supplier-alerts"

    # ── AWS / Bedrock ────────────────────────────────────────────────
    aws_region: str = "us-east-1"
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    bedrock_fast_model: str = "anthropic.claude-haiku-3-5-20241022"
    bedrock_full_model: str = "anthropic.claude-sonnet-4-20250514"

    # ── S3 ───────────────────────────────────────────────────────────
    s3_bucket: str = "supply-chain-agent-data"
    s3_prefix: str = "disruptions/"

    # ── SAP S/4HANA ──────────────────────────────────────────────────
    sap_base_url: str = "https://my-sap.example.com/sap/opu/odata4/sap"
    sap_username: str = ""
    sap_password: str = ""
    sap_client: str = "100"

    # ── Oracle SCM Cloud ─────────────────────────────────────────────
    oracle_base_url: str = "https://my-oracle.example.com/fscmRestApi/resources"
    oracle_token_url: str = "https://my-oracle.example.com/oauth2/token"
    oracle_client_id: str = ""
    oracle_client_secret: str = ""

    # ── Logistics carriers ───────────────────────────────────────────
    dhl_api_key: str = ""
    dhl_base_url: str = "https://api-eu.dhl.com"
    fedex_client_id: str = ""
    fedex_client_secret: str = ""
    fedex_base_url: str = "https://apis.fedex.com"
    maersk_api_key: str = ""
    maersk_base_url: str = "https://api.maersk.com"

    # ── Simulation ───────────────────────────────────────────────────
    simulation_iterations: int = 1000
    simulation_confidence_level: float = 0.95

    # ── MCP Server ───────────────────────────────────────────────────
    mcp_server_url: str = "http://localhost:3001"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "case_sensitive": False}


settings = Settings()
