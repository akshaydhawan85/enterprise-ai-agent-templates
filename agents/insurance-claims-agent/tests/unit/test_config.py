"""
Tests for application configuration.
"""

import pytest

from config import (
    Settings,
    DatabaseConfig,
    BedrockConfig,
    FraudConfig,
    ReserveConfig,
    ComplianceConfig,
    get_settings,
)


class TestSettings:
    def test_default_settings(self):
        settings = Settings()
        assert settings.app_name == "insurance-claims-agent"
        assert settings.app_env == "development"
        assert settings.app_port == 8000

    def test_is_development(self):
        settings = Settings()
        assert settings.is_development
        assert not settings.is_production


class TestDatabaseConfig:
    def test_defaults(self):
        config = DatabaseConfig()
        assert "claims_db" in config.url
        assert config.pool_size == 20
        assert config.max_overflow == 10


class TestBedrockConfig:
    def test_defaults(self):
        config = BedrockConfig()
        assert config.region == "us-east-1"
        assert "claude" in config.model_id or "anthropic" in config.model_id
        assert config.max_tokens == 4096
        assert config.max_rounds == 8


class TestFraudConfig:
    def test_defaults(self):
        config = FraudConfig()
        assert config.score_threshold == 0.7
        assert config.auto_refer_threshold == 0.85

    def test_threshold_relationship(self):
        config = FraudConfig()
        assert config.auto_refer_threshold > config.score_threshold


class TestReserveConfig:
    def test_defaults(self):
        config = ReserveConfig()
        assert config.confidence_level == 0.80
        assert config.loss_development_factor == 1.15


class TestComplianceConfig:
    def test_defaults(self):
        config = ComplianceConfig()
        assert config.default_state == "CA"
        assert config.prompt_pay_days == 30
        assert config.bad_faith_warning_days == 15


class TestGetSettings:
    def test_singleton(self):
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

    def test_complete_settings(self):
        settings = get_settings()
        assert settings.database is not None
        assert settings.bedrock is not None
        assert settings.fraud is not None
        assert settings.reserve is not None
        assert settings.compliance is not None
        assert settings.external is not None
        assert settings.mcp is not None
