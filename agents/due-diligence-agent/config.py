"""
Application configuration using pydantic-settings.

Loads settings from environment variables with sensible defaults
for local development. In production, values come from ECS task
environment, Secrets Manager references, or Parameter Store.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the M&A Due Diligence Agent."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # --- Application ---
    app_name: str = "M&A Due Diligence Agent"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # --- Database ---
    database_url: str = "postgresql+asyncpg://diligence:diligence@localhost:5432/diligence"
    db_pool_size: int = 20
    db_max_overflow: int = 10

    # --- AWS / Bedrock ---
    aws_region: str = "us-east-1"
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514-v1:0"
    bedrock_embedding_model_id: str = "amazon.titan-embed-text-v2:0"
    embedding_dimensions: int = 1024

    # --- S3 ---
    s3_bucket: str = "mna-diligence-docs"
    s3_endpoint_url: str | None = None  # For MinIO in local dev

    # --- OpenSearch ---
    opensearch_host: str = "localhost"
    opensearch_port: int = 9200
    opensearch_use_ssl: bool = False
    opensearch_username: str | None = None
    opensearch_password: str | None = None

    # --- Redis ---
    redis_url: str = "redis://localhost:6379/0"

    # --- Auth ---
    jwt_secret: str = "deal-platform-jwt-secret-replace-in-production"
    jwt_algorithm: str = "HS256"

    # --- Data Room ---
    datasite_api_url: str | None = None
    datasite_api_key: str | None = None
    intralinks_api_url: str | None = None
    intralinks_api_key: str | None = None

    # --- Pipeline ---
    chunk_max_tokens: int = 800
    chunk_overlap_tokens: int = 100
    max_extraction_batch_size: int = 5
    red_flag_search_top_k: int = 10

    # --- Search ---
    hybrid_vector_weight: float = 0.6
    hybrid_keyword_weight: float = 0.4
    rrf_k: int = 60


settings = Settings()
