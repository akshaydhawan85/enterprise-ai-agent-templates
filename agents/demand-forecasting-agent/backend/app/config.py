"""Application configuration driven by environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Demand Forecasting Agent configuration."""

    # ── Application ──────────────────────────────────────────────────────
    app_name: str = "Demand Forecasting Agent"
    debug: bool = False
    environment: str = "development"
    log_level: str = "INFO"

    # ── Database ─────────────────────────────────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./demand_forecast.db"
    db_echo: bool = False

    # ── Auth / JWT ───────────────────────────────────────────────────────
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 480  # 8 hours

    # ── AWS Bedrock ──────────────────────────────────────────────────────
    aws_region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-sonnet-4-20250514"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = 0.3

    # ── Forecasting defaults ─────────────────────────────────────────────
    default_forecast_horizon: int = 12  # months
    default_confidence_level: float = 0.95
    default_seasonal_period: int = 12
    min_history_periods: int = 24  # require >= 2 years of data
    max_forecast_horizon: int = 36

    # ── Inventory defaults ───────────────────────────────────────────────
    default_service_level: float = 0.95
    default_lead_time_days: int = 14
    default_review_period_days: int = 7
    holding_cost_pct: float = 0.25  # 25% of unit cost per year
    ordering_cost_default: float = 50.0

    # ── Accuracy tracking ────────────────────────────────────────────────
    tracking_signal_limit: float = 4.0
    bias_alert_threshold: float = 10.0  # percent

    # ── MCP server ───────────────────────────────────────────────────────
    mcp_server_host: str = "0.0.0.0"
    mcp_server_port: int = 8001

    # ── CORS ─────────────────────────────────────────────────────────────
    cors_origins: list[str] = Field(default=["http://localhost:5173", "http://localhost:3000"])

    model_config = {"env_prefix": "DF_", "env_file": ".env", "extra": "ignore"}


settings = Settings()
