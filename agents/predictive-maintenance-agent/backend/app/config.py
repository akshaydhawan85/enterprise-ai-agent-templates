"""Application configuration via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration loaded from environment / .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # ---------- general ----------
    app_name: str = "Predictive Maintenance Agent"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = True
    log_level: str = "INFO"

    # ---------- database ----------
    database_url: str = "sqlite+aiosqlite:///./predictive_maintenance.db"
    db_echo: bool = False

    # ---------- auth / JWT ----------
    jwt_secret: str = "change-me-in-production-predictive-maintenance-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 480

    # ---------- AWS Bedrock ----------
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = 0.3

    # ---------- MCP ----------
    mcp_server_url: str = "http://localhost:8001"

    # ---------- anomaly detection ----------
    zscore_threshold: float = 3.0
    iqr_multiplier: float = 1.5
    anomaly_window_hours: int = 24
    rate_of_change_multiplier: float = 5.0
    multi_sensor_min_count: int = 2

    # ---------- degradation / prediction ----------
    default_failure_threshold: float = 0.8
    confidence_levels: list[float] = [0.80, 0.95]
    health_index_weights: dict[str, float] = {
        "vibration": 0.30,
        "temperature": 0.25,
        "pressure": 0.20,
        "current": 0.15,
        "flow_rate": 0.10,
    }

    # ---------- maintenance scheduling ----------
    default_maintenance_cost: float = 5000.0
    default_failure_cost: float = 50000.0
    min_maintenance_lead_days: int = 2
    shift_start_hour: int = 6
    shift_end_hour: int = 22

    # ---------- parts optimisation ----------
    default_holding_cost_rate: float = 0.25
    default_order_cost: float = 150.0
    default_service_level: float = 0.95

    # ---------- CORS ----------
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
