"""Application configuration and settings."""

from __future__ import annotations

import os
from enum import Enum
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings


class LLMProvider(str, Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    BEDROCK = "bedrock"


class ProcessType(str, Enum):
    SEQUENTIAL = "sequential"
    HIERARCHICAL = "hierarchical"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "CrewAI Research Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = "sqlite+aiosqlite:///./research_agent.db"

    # Auth / JWT
    jwt_secret: str = "crewai-research-agent-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 480

    # LLM Configuration
    llm_provider: LLMProvider = LLMProvider.ANTHROPIC
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    aws_region: str = "us-east-1"
    aws_bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514-v1:0"

    # Default LLM model per provider
    anthropic_model: str = "anthropic/claude-sonnet-4-20250514"
    openai_model: str = "openai/gpt-4o"
    bedrock_model: str = "bedrock/anthropic.claude-sonnet-4-20250514-v1:0"

    # Crew defaults
    default_process_type: ProcessType = ProcessType.SEQUENTIAL
    max_crew_execution_time: int = 600  # seconds
    max_concurrent_crews: int = 5
    verbose_agents: bool = True

    # Tool configuration
    serpapi_key: Optional[str] = None
    tavily_api_key: Optional[str] = None
    sec_api_key: Optional[str] = None
    news_api_key: Optional[str] = None

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # MCP
    mcp_server_port: int = 8001

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    @property
    def active_llm_model(self) -> str:
        """Return the model string for the currently configured provider."""
        mapping = {
            LLMProvider.ANTHROPIC: self.anthropic_model,
            LLMProvider.OPENAI: self.openai_model,
            LLMProvider.BEDROCK: self.bedrock_model,
        }
        return mapping[self.llm_provider]


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
