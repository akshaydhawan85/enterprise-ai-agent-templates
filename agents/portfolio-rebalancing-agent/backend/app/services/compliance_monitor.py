"""Investment compliance monitoring engine.

Checks portfolios against investment guidelines: concentration limits,
restricted lists, ESG screens, IPS constraints, and regulatory rules.
Supports both pre-trade and post-trade compliance checks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set



# Holdings with these security_type values are diversified funds, exempt from concentration limits
FUND_SECURITY_TYPES = {"etf", "mutual_fund", "index_fund"}

class ViolationSeverity(str, Enum):
    HARD = "hard"      # Must trade immediately
    SOFT = "soft"      # Cure within period
    WARNING = "warning"


class RuleType(str, Enum):
    CONCENTRATION = "concentration"
    RESTRICTED_LIST = "restricted_list"
    ESG_SCREEN = "esg_screen"
    DIVERSIFICATION = "diversification"
    RISK_TOLERANCE = "risk_tolerance"
    REGULATORY = "regulatory"
    LIQUIDITY = "liquidity"
    CUSTOM = "custom"


@dataclass
class ComplianceRule:
    """Definition of a compliance rule."""
    rule_type: RuleType
    rule_name: str
    description: str
    parameters: Dict[str, Any]
    severity: ViolationSeverity = ViolationSeverity.SOFT
    is_active: bool = True


@dataclass
class Violation:
    """A single compliance violation."""
    rule_name: str
    rule_type: RuleType
    description: str
    severity: ViolationSeverity
    current_value: str
    limit_value: str
    affected_security: Optional[str] = None
    affected_sector: Optional[str] = None
    remediation: Optional[str] = None


@dataclass
class ComplianceReport:
    """Complete compliance check result for a portfolio."""
    portfolio_id: str
    is_compliant: bool
    violations: List[Violation]
    hard_breaches: int
    soft_breaches: int
    warnings: int
    rules_checked: int
    checked_at: datetime = field(default_factory=datetime.utcnow)


# Default ESG exclusion screens
DEFAULT_ESG_EXCLUSIONS: Dict[str, Set[str]] = {
    "tobacco": {"PM", "MO", "BTI", "IMBBY", "JAPAY"},
    "weapons": {"LMT", "RTX", "NOC", "BA", "GD", "LHX"},
    "fossil_fuels": {"XOM", "CVX", "COP", "EOG", "SLB", "OXY", "PSX", "VLO", "MPC", "PBF"},
    "gambling": {"MGM", "WYNN", "LVS", "DKNG", "FLUT"},
    "private_prisons": {"CXW", "GEO"},
}


class ComplianceMonitor:
    """Monitors portfolio compliance with investment guidelines."""

    def __init__(
        self,
        single_security_limit_pct: float = 5.0,
        single_issuer_limit_pct: float = 10.0,
        single_sector_limit_pct: float = 25.0,
    ):
        self.single_security_limit = single_security_limit_pct
        self.single_issuer_limit = single_issuer_limit_pct
        self.single_sector_limit = single_sector_limit_pct

    # -------------------------------------------------------------------
    # Full compliance check
    # -------------------------------------------------------------------

    def check_compliance(
        self,
        portfolio_id: str,
        holdings: List[Dict[str, Any]],
        total_value: float,
        rules: Optional[List[ComplianceRule]] = None,
        restricted_list: Optional[Set[str]] = None,
        esg_screens: Optional[List[str]] = None,
    ) -> ComplianceReport:
        """Run all compliance checks for a portfolio."""
        violations: List[Violation] = []

        violations.extend(self.check_concentration_limits(holdings, total_value))

        if restricted_list:
            violations.extend(self.check_restricted_list(holdings, restricted_list))

        if esg_screens:
            violations.extend(self.check_esg_screens(holdings, esg_screens))

        violations.extend(self.check_diversification_rules(holdings, total_value))

        if rules:
            for rule in rules:
                if not rule.is_active:
                    continue
                custom_violations = self._check_custom_rule(rule, holdings, total_value)
                violations.extend(custom_violations)

        hard = sum(1 for v in violations if v.severity == ViolationSeverity.HARD)
        soft = sum(1 for v in violations if v.severity == ViolationSeverity.SOFT)
        warns = sum(1 for v in violations if v.severity == ViolationSeverity.WARNING)
        rules_checked = 3 + (len(rules) if rules else 0) + (1 if restricted_list else 0) + (1 if esg_screens else 0)

        return ComplianceReport(
            portfolio_id=portfolio_id,
            is_compliant=hard == 0 and soft == 0,
            violations=violations,
            hard_breaches=hard,
            soft_breaches=soft,
            warnings=warns,
            rules_checked=rules_checked,
        )

    # -------------------------------------------------------------------
    # Concentration limits
    # -------------------------------------------------------------------

    def check_concentration_limits(
        self,
        holdings: List[Dict[str, Any]],
        total_value: float,
    ) -> List[Violation]:
        """Check single security, issuer, and sector concentration limits."""
        violations: List[Violation] = []
        if total_value <= 0:
            return violations

        # Diversified funds are exempt: a 60/40 VTI/AGG portfolio is not concentrated in one
        # security, issuer (the fund sponsor) or sector
        holdings = [h for h in holdings if (h.get("security_type") or "").lower() not in FUND_SECURITY_TYPES]

        for h in holdings:
            weight = h.get("market_value", 0) / total_value * 100
            symbol = h.get("symbol", "UNKNOWN")

            if weight > self.single_security_limit:
                severity = ViolationSeverity.HARD if weight > self.single_security_limit * 2 else ViolationSeverity.SOFT
                violations.append(Violation(
                    rule_name="single_security_concentration",
                    rule_type=RuleType.CONCENTRATION,
                    description=f"Security {symbol} weight {weight:.1f}% exceeds {self.single_security_limit}% limit",
                    severity=severity,
                    current_value=f"{weight:.1f}%",
                    limit_value=f"{self.single_security_limit}%",
                    affected_security=symbol,
                    remediation=f"Reduce {symbol} position by {weight - self.single_security_limit:.1f}pp",
                ))

        issuer_weights: Dict[str, float] = {}
        for h in holdings:
            issuer = h.get("issuer", h.get("symbol", "UNKNOWN"))
            mv = h.get("market_value", 0)
            issuer_weights[issuer] = issuer_weights.get(issuer, 0) + mv

        for issuer, mv in issuer_weights.items():
            weight = mv / total_value * 100
            if weight > self.single_issuer_limit:
                severity = ViolationSeverity.HARD if weight > self.single_issuer_limit * 2 else ViolationSeverity.SOFT
                violations.append(Violation(
                    rule_name="single_issuer_concentration",
                    rule_type=RuleType.CONCENTRATION,
                    description=f"Issuer {issuer} weight {weight:.1f}% exceeds {self.single_issuer_limit}% limit",
                    severity=severity,
                    current_value=f"{weight:.1f}%",
                    limit_value=f"{self.single_issuer_limit}%",
                    affected_security=issuer,
                    remediation=f"Reduce {issuer} exposure by {weight - self.single_issuer_limit:.1f}pp",
                ))

        sector_weights: Dict[str, float] = {}
        for h in holdings:
            sector = h.get("sector", "unknown")
            mv = h.get("market_value", 0)
            sector_weights[sector] = sector_weights.get(sector, 0) + mv

        for sector, mv in sector_weights.items():
            weight = mv / total_value * 100
            if weight > self.single_sector_limit:
                violations.append(Violation(
                    rule_name="single_sector_concentration",
                    rule_type=RuleType.CONCENTRATION,
                    description=f"Sector {sector} weight {weight:.1f}% exceeds {self.single_sector_limit}% limit",
                    severity=ViolationSeverity.SOFT,
                    current_value=f"{weight:.1f}%",
                    limit_value=f"{self.single_sector_limit}%",
                    affected_sector=sector,
                    remediation=f"Reduce {sector} exposure by {weight - self.single_sector_limit:.1f}pp",
                ))

        return violations

    # -------------------------------------------------------------------
    # Restricted list
    # -------------------------------------------------------------------

    def check_restricted_list(
        self,
        holdings: List[Dict[str, Any]],
        restricted: Set[str],
    ) -> List[Violation]:
        """Check if any holdings are on the restricted securities list."""
        violations: List[Violation] = []
        for h in holdings:
            symbol = h.get("symbol", "")
            if symbol in restricted:
                violations.append(Violation(
                    rule_name="restricted_security",
                    rule_type=RuleType.RESTRICTED_LIST,
                    description=f"Security {symbol} is on the restricted list and must be liquidated",
                    severity=ViolationSeverity.HARD,
                    current_value=f"{h.get('market_value', 0):.2f}",
                    limit_value="0",
                    affected_security=symbol,
                    remediation=f"Sell entire position in {symbol}",
                ))
        return violations

    # -------------------------------------------------------------------
    # ESG screens
    # -------------------------------------------------------------------

    def check_esg_screens(
        self,
        holdings: List[Dict[str, Any]],
        screens: List[str],
        custom_exclusions: Optional[Dict[str, Set[str]]] = None,
    ) -> List[Violation]:
        """Check holdings against ESG exclusion screens."""
        exclusions = custom_exclusions or DEFAULT_ESG_EXCLUSIONS
        violations: List[Violation] = []

        excluded_symbols: Set[str] = set()
        for screen in screens:
            excluded_symbols.update(exclusions.get(screen, set()))

        for h in holdings:
            symbol = h.get("symbol", "")
            if symbol in excluded_symbols:
                screen_names = [s for s in screens if symbol in exclusions.get(s, set())]
                violations.append(Violation(
                    rule_name="esg_exclusion",
                    rule_type=RuleType.ESG_SCREEN,
                    description=f"Security {symbol} violates ESG screen(s): {', '.join(screen_names)}",
                    severity=ViolationSeverity.SOFT,
                    current_value=symbol,
                    limit_value="excluded",
                    affected_security=symbol,
                    remediation=f"Sell {symbol} and replace with ESG-compliant alternative",
                ))

        return violations

    # -------------------------------------------------------------------
    # Diversification (75-5-10 rule for RICs)
    # -------------------------------------------------------------------

    def check_diversification_rules(
        self,
        holdings: List[Dict[str, Any]],
        total_value: float,
    ) -> List[Violation]:
        """Check the Investment Company Act 75-5-10 diversification rule.

        - 75%+ of assets must be invested in securities of other issuers
        - No more than 5% in any one issuer within the 75% bucket
        - No more than 10% of outstanding voting securities of any issuer
        """
        violations: List[Violation] = []
        if total_value <= 0:
            return violations

        issuer_weights: Dict[str, float] = {}
        for h in holdings:
            issuer = h.get("issuer", h.get("symbol", "UNKNOWN"))
            mv = h.get("market_value", 0)
            issuer_weights[issuer] = issuer_weights.get(issuer, 0) + mv / total_value * 100

        over_5_total = sum(w for w in issuer_weights.values() if w > 5)
        if over_5_total > 25:
            violations.append(Violation(
                rule_name="ric_75_5_10_rule",
                rule_type=RuleType.REGULATORY,
                description=f"Concentrated positions (>5% each) total {over_5_total:.1f}%, exceeding 25% limit",
                severity=ViolationSeverity.WARNING,
                current_value=f"{over_5_total:.1f}%",
                limit_value="25%",
                remediation="Reduce concentrated positions so aggregate does not exceed 25%",
            ))

        return violations

    # -------------------------------------------------------------------
    # Pre-trade compliance
    # -------------------------------------------------------------------

    def pre_trade_check(
        self,
        holdings: List[Dict[str, Any]],
        total_value: float,
        proposed_trades: List[Dict[str, Any]],
        restricted_list: Optional[Set[str]] = None,
        esg_screens: Optional[List[str]] = None,
    ) -> ComplianceReport:
        """Check proposed trades for compliance BEFORE execution."""
        violations: List[Violation] = []

        if restricted_list:
            for trade in proposed_trades:
                if trade.get("side") == "buy" and trade.get("symbol") in restricted_list:
                    violations.append(Violation(
                        rule_name="pre_trade_restricted",
                        rule_type=RuleType.RESTRICTED_LIST,
                        description=f"Cannot buy {trade['symbol']}: on restricted list",
                        severity=ViolationSeverity.HARD,
                        current_value=trade.get("symbol", ""),
                        limit_value="restricted",
                        affected_security=trade.get("symbol"),
                    ))

        pro_forma_holdings = self._apply_trades_to_holdings(holdings, proposed_trades)
        new_total = total_value + sum(
            t.get("amount", 0) * (1 if t.get("side") == "sell" else -1) for t in proposed_trades
        )

        violations.extend(self.check_concentration_limits(pro_forma_holdings, new_total))

        if esg_screens:
            violations.extend(self.check_esg_screens(pro_forma_holdings, esg_screens))

        hard = sum(1 for v in violations if v.severity == ViolationSeverity.HARD)
        soft = sum(1 for v in violations if v.severity == ViolationSeverity.SOFT)
        warns = sum(1 for v in violations if v.severity == ViolationSeverity.WARNING)

        return ComplianceReport(
            portfolio_id="pre_trade",
            is_compliant=hard == 0 and soft == 0,
            violations=violations,
            hard_breaches=hard,
            soft_breaches=soft,
            warnings=warns,
            rules_checked=3,
        )

    # -------------------------------------------------------------------
    # Risk tolerance check
    # -------------------------------------------------------------------

    def check_risk_tolerance(
        self,
        portfolio_risk_level: str,
        equity_weight: float,
        max_drawdown: float,
    ) -> List[Violation]:
        """Validate portfolio risk against the client's stated risk tolerance."""
        violations: List[Violation] = []
        limits = {
            "conservative": {"max_equity": 30, "max_drawdown": 0.10},
            "moderate_conservative": {"max_equity": 45, "max_drawdown": 0.15},
            "moderate": {"max_equity": 65, "max_drawdown": 0.25},
            "moderate_aggressive": {"max_equity": 80, "max_drawdown": 0.35},
            "aggressive": {"max_equity": 100, "max_drawdown": 0.50},
        }
        risk_limits = limits.get(portfolio_risk_level, limits["moderate"])

        if equity_weight > risk_limits["max_equity"]:
            violations.append(Violation(
                rule_name="risk_tolerance_equity",
                rule_type=RuleType.RISK_TOLERANCE,
                description=f"Equity weight {equity_weight:.0f}% exceeds max {risk_limits['max_equity']}% for {portfolio_risk_level} risk",
                severity=ViolationSeverity.SOFT,
                current_value=f"{equity_weight:.0f}%",
                limit_value=f"{risk_limits['max_equity']}%",
                remediation=f"Reduce equity allocation by {equity_weight - risk_limits['max_equity']:.0f}pp",
            ))

        if max_drawdown > risk_limits["max_drawdown"]:
            violations.append(Violation(
                rule_name="risk_tolerance_drawdown",
                rule_type=RuleType.RISK_TOLERANCE,
                description=f"Max drawdown {max_drawdown:.1%} exceeds limit {risk_limits['max_drawdown']:.0%} for {portfolio_risk_level} risk",
                severity=ViolationSeverity.WARNING,
                current_value=f"{max_drawdown:.1%}",
                limit_value=f"{risk_limits['max_drawdown']:.0%}",
            ))

        return violations

    # -------------------------------------------------------------------
    # Liquidity check
    # -------------------------------------------------------------------

    def check_liquidity(
        self,
        holdings: List[Dict[str, Any]],
        total_value: float,
        max_illiquid_pct: float = 15.0,
    ) -> List[Violation]:
        """Check that illiquid positions don't exceed the limit."""
        violations: List[Violation] = []
        if total_value <= 0:
            return violations

        illiquid_value = sum(
            h.get("market_value", 0) for h in holdings
            if h.get("asset_class") in ("alternatives", "real_estate", "private_equity")
        )
        illiquid_pct = illiquid_value / total_value * 100

        if illiquid_pct > max_illiquid_pct:
            violations.append(Violation(
                rule_name="liquidity_constraint",
                rule_type=RuleType.LIQUIDITY,
                description=f"Illiquid positions {illiquid_pct:.1f}% exceed {max_illiquid_pct}% limit",
                severity=ViolationSeverity.SOFT,
                current_value=f"{illiquid_pct:.1f}%",
                limit_value=f"{max_illiquid_pct}%",
                remediation=f"Reduce illiquid exposure by {illiquid_pct - max_illiquid_pct:.1f}pp",
            ))

        return violations

    # -------------------------------------------------------------------
    # Private helpers
    # -------------------------------------------------------------------

    def _check_custom_rule(
        self, rule: ComplianceRule, holdings: List[Dict[str, Any]], total_value: float
    ) -> List[Violation]:
        """Evaluate a custom compliance rule."""
        violations: List[Violation] = []
        params = rule.parameters

        if rule.rule_type == RuleType.CONCENTRATION:
            max_weight = params.get("max_weight_pct", 100)
            target_field = params.get("field", "symbol")
            for h in holdings:
                weight = h.get("market_value", 0) / total_value * 100 if total_value > 0 else 0
                if weight > max_weight:
                    violations.append(Violation(
                        rule_name=rule.rule_name,
                        rule_type=rule.rule_type,
                        description=f"{rule.description}: {h.get(target_field)} at {weight:.1f}%",
                        severity=rule.severity,
                        current_value=f"{weight:.1f}%",
                        limit_value=f"{max_weight}%",
                        affected_security=h.get("symbol"),
                    ))

        elif rule.rule_type == RuleType.CUSTOM:
            min_weight = params.get("min_weight_pct")
            max_weight = params.get("max_weight_pct")
            asset_class = params.get("asset_class")
            if asset_class and total_value > 0:
                class_value = sum(
                    h.get("market_value", 0) for h in holdings
                    if h.get("asset_class") == asset_class
                )
                weight = class_value / total_value * 100
                if min_weight is not None and weight < min_weight:
                    violations.append(Violation(
                        rule_name=rule.rule_name,
                        rule_type=rule.rule_type,
                        description=f"{asset_class} weight {weight:.1f}% below minimum {min_weight}%",
                        severity=rule.severity,
                        current_value=f"{weight:.1f}%",
                        limit_value=f"min {min_weight}%",
                    ))
                if max_weight is not None and weight > max_weight:
                    violations.append(Violation(
                        rule_name=rule.rule_name,
                        rule_type=rule.rule_type,
                        description=f"{asset_class} weight {weight:.1f}% above maximum {max_weight}%",
                        severity=rule.severity,
                        current_value=f"{weight:.1f}%",
                        limit_value=f"max {max_weight}%",
                    ))

        return violations

    def _apply_trades_to_holdings(
        self,
        holdings: List[Dict[str, Any]],
        trades: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Apply proposed trades to create pro-forma holdings."""
        holdings_map: Dict[str, Dict[str, Any]] = {}
        for h in holdings:
            symbol = h.get("symbol", "")
            holdings_map[symbol] = dict(h)

        for trade in trades:
            symbol = trade.get("symbol", "")
            amount = trade.get("amount", trade.get("estimated_amount", 0))
            if trade.get("side") == "buy":
                if symbol in holdings_map:
                    holdings_map[symbol]["market_value"] = holdings_map[symbol].get("market_value", 0) + amount
                else:
                    holdings_map[symbol] = {
                        "symbol": symbol,
                        "market_value": amount,
                        "sector": trade.get("sector", "unknown"),
                        "issuer": trade.get("issuer", symbol),
                        "asset_class": trade.get("asset_class", "equity"),
                    }
            elif trade.get("side") == "sell":
                if symbol in holdings_map:
                    holdings_map[symbol]["market_value"] = max(
                        0, holdings_map[symbol].get("market_value", 0) - amount
                    )

        return [h for h in holdings_map.values() if h.get("market_value", 0) > 0]
