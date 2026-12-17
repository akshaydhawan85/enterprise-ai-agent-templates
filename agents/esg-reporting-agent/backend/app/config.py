"""Application configuration with environment variable loading."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Settings:
    """Central configuration loaded from environment variables."""

    # Application
    app_name: str = "ESG Reporting Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "postgresql+asyncpg://esg:esg@localhost:5432/esg_reporting"
    database_echo: bool = False

    # JWT Auth
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 60

    # AWS Bedrock
    aws_region: str = "us-east-1"
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    bedrock_model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0"
    bedrock_max_tokens: int = 4096

    # MCP Server
    mcp_server_url: str = "http://localhost:8001"

    # CORS
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173"])

    @classmethod
    def from_env(cls) -> "Settings":
        """Load settings from environment variables with ESG_ prefix."""
        kwargs: dict = {}
        for fld_name in cls.__dataclass_fields__:
            env_key = f"ESG_{fld_name.upper()}"
            value = os.environ.get(env_key)
            if value is not None:
                fld = cls.__dataclass_fields__[fld_name]
                if fld.type == "bool":
                    kwargs[fld_name] = value.lower() in ("true", "1", "yes")
                elif fld.type == "int":
                    kwargs[fld_name] = int(value)
                elif fld.type == "list[str]":
                    kwargs[fld_name] = [s.strip() for s in value.split(",")]
                else:
                    kwargs[fld_name] = value
        return cls(**kwargs)


settings = Settings.from_env()
