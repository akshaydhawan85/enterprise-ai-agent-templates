"""Application configuration using Pydantic Settings."""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Central configuration loaded from environment variables."""

    # AWS
    AWS_REGION: str = Field(default="us-east-1", description="AWS region for all services")
    BEDROCK_MODEL_ID: str = Field(
        default="anthropic.claude-sonnet-4-20250514",
        description="Bedrock model identifier for the Converse API",
    )
    S3_BUCKET: str = Field(default="regulatory-change-agent-docs", description="S3 bucket for regulation documents")

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/regchange",
        description="Async SQLAlchemy database URL",
    )

    # Redis
    REDIS_URL: str = Field(default="redis://localhost:6379/0", description="Redis connection URL")

    # External APIs
    SEC_EDGAR_USER_AGENT: str = Field(
        default="CompanyName admin@company.com",
        description="User-Agent header required by SEC EDGAR API (must include company + email)",
    )

    # Logging
    LOG_LEVEL: str = Field(default="INFO", description="Python logging level")

    # Auth
    API_SECRET_KEY: str = Field(
        default="change-me-in-production",
        description="Secret key for signing tokens",
    )
    MCP_BEARER_TOKEN: str = Field(
        default="change-me-mcp-token",
        description="Bearer token the MCP server presents to the Python backend",
    )

    # Server
    HOST: str = Field(default="0.0.0.0", description="Bind host")
    PORT: int = Field(default=8000, description="Bind port")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


settings = Settings()
