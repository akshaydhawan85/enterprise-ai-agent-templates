"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import List


@dataclass(frozen=True)
class Settings:
    """Immutable application settings."""

    # --- Application ---
    app_name: str = "Store Operations AI Agent"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000
    allowed_origins: List[str] = field(default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"])

    # --- Database ---
    database_url: str = "postgresql+asyncpg://store_ops:store_ops@localhost:5432/store_operations"
    db_pool_size: int = 20
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_echo: bool = False

    # --- Redis ---
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_seconds: int = 300

    # --- Auth ---
    jwt_secret_key: str = "change-me-in-production-use-a-real-secret"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480
    jwt_refresh_token_expire_days: int = 30

    # --- AWS Bedrock ---
    aws_region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = 0.3
    bedrock_top_p: float = 0.9

    # --- Retail Defaults ---
    default_labor_pct_target: float = 12.0
    default_shrinkage_target: float = 1.4
    default_conversion_target: float = 25.0
    default_upt_target: float = 3.0
    default_atv_target: float = 45.0
    max_weekly_hours_fulltime: int = 40
    max_weekly_hours_parttime: int = 28
    min_rest_between_shifts_hours: int = 10
    meal_break_threshold_hours: float = 5.0
    rest_break_threshold_hours: float = 4.0
    predictive_schedule_notice_days: int = 14

    # --- Cycle Count ---
    cycle_count_a_frequency_days: int = 30
    cycle_count_b_frequency_days: int = 90
    cycle_count_c_frequency_days: int = 365
    inventory_variance_threshold_pct: float = 2.0
    on_hand_accuracy_target: float = 95.0


def _load_settings() -> Settings:
    """Build Settings from environment, falling back to defaults."""
    kwargs: dict = {}
    field_types = {f.name: f.type for f in Settings.__dataclass_fields__.values()}

    for key, ftype in field_types.items():
        env_val = os.environ.get(key.upper())
        if env_val is None:
            continue
        if ftype == "bool":
            kwargs[key] = env_val.lower() in ("1", "true", "yes")
        elif ftype == "int":
            kwargs[key] = int(env_val)
        elif ftype == "float":
            kwargs[key] = float(env_val)
        elif ftype == "List[str]":
            kwargs[key] = [s.strip() for s in env_val.split(",")]
        else:
            kwargs[key] = env_val
    return Settings(**kwargs)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return _load_settings()
