"""Application configuration via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration sourced from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_name: str = "Patent Search & Analysis Agent"
    app_version: str = "1.0.0"
    debug: bool = False

    # Database
    database_url: str = "postgresql+asyncpg://patent:patent@localhost:5432/patent_search"
    database_echo: bool = False

    # JWT / Auth
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 480  # 8 hours

    # AWS Bedrock
    aws_region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514"
    bedrock_max_tokens: int = 4096

    # Patent API keys
    uspto_api_key: str = ""
    epo_consumer_key: str = ""
    epo_consumer_secret: str = ""
    google_patents_api_key: str = ""

    # Search defaults
    default_max_results: int = 50
    similarity_threshold: float = 0.65
    max_concurrent_searches: int = 5

    # Monitoring
    monitor_check_interval_hours: int = 24
    max_monitored_queries: int = 100

    # MCP
    mcp_server_host: str = "0.0.0.0"
    mcp_server_port: int = 3100

    # CORS
    cors_origins: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    @property
    def async_database_url(self) -> str:
        return self.database_url


@lru_cache()
def get_settings() -> Settings:
    return Settings()
