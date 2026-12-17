"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    """Immutable application settings."""

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    DATABASE_URL: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://benefits:benefits@localhost:5432/benefits_eligibility",
        )
    )

    # ------------------------------------------------------------------
    # AWS Bedrock
    # ------------------------------------------------------------------
    AWS_REGION: str = field(default_factory=lambda: os.getenv("AWS_REGION", "us-east-1"))
    BEDROCK_MODEL_ID: str = field(
        default_factory=lambda: os.getenv(
            "BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0"
        )
    )
    BEDROCK_MAX_TOKENS: int = field(
        default_factory=lambda: int(os.getenv("BEDROCK_MAX_TOKENS", "4096"))
    )

    # ------------------------------------------------------------------
    # Auth / JWT
    # ------------------------------------------------------------------
    JWT_SECRET: str = field(
        default_factory=lambda: os.getenv("JWT_SECRET", "change-me-in-production")
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_MINUTES: int = field(
        default_factory=lambda: int(os.getenv("JWT_EXPIRY_MINUTES", "480"))
    )

    # ------------------------------------------------------------------
    # MCP Server
    # ------------------------------------------------------------------
    MCP_SERVER_URL: str = field(
        default_factory=lambda: os.getenv("MCP_SERVER_URL", "http://localhost:8001")
    )

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    LOG_LEVEL: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    CORS_ORIGINS: list[str] = field(
        default_factory=lambda: os.getenv(
            "CORS_ORIGINS", "http://localhost:5173"
        ).split(",")
    )

    # ------------------------------------------------------------------
    # Federal Poverty Level (FPL) 2024 – 48 contiguous states + DC
    # ------------------------------------------------------------------
    FPL_BASE: int = 15_060
    FPL_INCREMENT: int = 5_380

    # ------------------------------------------------------------------
    # SNAP thresholds & maximums (FY 2024)
    # ------------------------------------------------------------------
    SNAP_GROSS_INCOME_PCT: int = 130
    SNAP_NET_INCOME_PCT: int = 100
    SNAP_RESOURCE_LIMIT: int = 2_750
    SNAP_RESOURCE_LIMIT_ELDERLY: int = 4_250
    SNAP_STANDARD_DEDUCTIONS: dict[str, int] = field(
        default_factory=lambda: {
            "1-3": 198,
            "4": 208,
            "5": 244,
            "6+": 279,
        }
    )
    SNAP_EARNED_INCOME_DEDUCTION_PCT: int = 20
    SNAP_DEPENDENT_CARE_MAX_CHILD: int = 200
    SNAP_DEPENDENT_CARE_MAX_ADULT: int = 175
    SNAP_MEDICAL_THRESHOLD: int = 35
    SNAP_EXCESS_SHELTER_CAP: int = 672
    SNAP_MAX_ALLOTMENTS: dict[int, int] = field(
        default_factory=lambda: {
            1: 292,
            2: 536,
            3: 768,
            4: 975,
            5: 1_164,
            6: 1_397,
            7: 1_544,
            8: 1_766,
        }
    )
    SNAP_MIN_BENEFIT: int = 23
    SNAP_NET_INCOME_MULTIPLIER: float = 0.30
    SNAP_EXPEDITED_INCOME_THRESHOLD: int = 150
    SNAP_EXPEDITED_RESOURCE_THRESHOLD: int = 100

    # ------------------------------------------------------------------
    # Medicaid (MAGI) thresholds – expansion state defaults
    # ------------------------------------------------------------------
    MEDICAID_CHILDREN_PCT: int = 300
    MEDICAID_PREGNANT_PCT: int = 200
    MEDICAID_ADULT_EXPANSION_PCT: int = 138
    MEDICAID_INCOME_DISREGARD_PCT: int = 5

    # ------------------------------------------------------------------
    # TANF defaults (example state)
    # ------------------------------------------------------------------
    TANF_LIFETIME_MONTHS: int = 60
    TANF_GRANT_FAMILY_3: int = 403

    # ------------------------------------------------------------------
    # Housing (Section 8)
    # ------------------------------------------------------------------
    HOUSING_INCOME_PCT_AMI: int = 50
    HOUSING_TENANT_CONTRIBUTION_PCT: int = 30

    # ------------------------------------------------------------------
    # LIHEAP
    # ------------------------------------------------------------------
    LIHEAP_INCOME_PCT_FPL: int = 150

    # ------------------------------------------------------------------
    # WIC
    # ------------------------------------------------------------------
    WIC_INCOME_PCT_FPL: int = 185
    WIC_MAX_CHILD_AGE: int = 5

    # ------------------------------------------------------------------
    # Notice / due-process
    # ------------------------------------------------------------------
    ADEQUATE_NOTICE_DAYS: int = 10
    FAIR_HEARING_WINDOW_DAYS: int = 90
    INITIAL_APP_PROCESSING_DAYS: int = 30
    EXPEDITED_PROCESSING_DAYS: int = 7

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def fpl_for_size(self, household_size: int) -> int:
        """Return the annual FPL for a given household size."""
        if household_size < 1:
            raise ValueError("Household size must be >= 1")
        return self.FPL_BASE + self.FPL_INCREMENT * (household_size - 1)

    def fpl_monthly(self, household_size: int, pct: int = 100) -> float:
        """Return monthly FPL at a given percentage for household size."""
        return (self.fpl_for_size(household_size) * pct / 100) / 12

    def snap_standard_deduction(self, household_size: int) -> int:
        """Return the SNAP standard deduction for a household size."""
        if household_size <= 3:
            return self.SNAP_STANDARD_DEDUCTIONS["1-3"]
        if household_size == 4:
            return self.SNAP_STANDARD_DEDUCTIONS["4"]
        if household_size == 5:
            return self.SNAP_STANDARD_DEDUCTIONS["5"]
        return self.SNAP_STANDARD_DEDUCTIONS["6+"]

    def snap_max_allotment(self, household_size: int) -> int:
        """Return the SNAP maximum allotment for a household size."""
        if household_size <= 0:
            return 0
        if household_size <= 8:
            return self.SNAP_MAX_ALLOTMENTS[household_size]
        extra = household_size - 8
        return self.SNAP_MAX_ALLOTMENTS[8] + extra * 221


settings = Settings()
