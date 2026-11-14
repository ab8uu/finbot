"""Every rule version FinBot can run, each proven by its own worked cases first (UC-11 E3.3).

Adding a tax year means adding a rule file and listing it in ``RULES``. When
the registry is built, every version's worked cases are executed. A version
whose cases fail is recorded as BLOCKED: it stays listed, so the failure is
visible, but the selector never returns it, and a calculation that needs it
is declined. It never falls back to a neighbouring version - a neighbouring
version is a different law.

Reporting a blocked version (log, audit entry, email to the admin) happens
where the registry is built, because that is where the database and the
outbox are; ``RuleRegistry.blocked`` lists what to report.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finbot.services.reasoning.rules import (
    salary_tax_ty2023_v1,
    salary_tax_ty2024_v1,
    salary_tax_ty2025_v1,
    salary_tax_ty2026_v1,
    salary_tax_ty2027_v1,
)
from finbot.services.reasoning.rules.base import SalaryTaxRule, WorkedCase

RULES: tuple[SalaryTaxRule, ...] = (
    salary_tax_ty2023_v1.RULE,
    salary_tax_ty2024_v1.RULE,
    salary_tax_ty2025_v1.RULE,
    salary_tax_ty2026_v1.RULE,
    salary_tax_ty2027_v1.RULE,
)


class RuleUnavailableError(Exception):
    """No usable rule version covers the date (UC-11 E1.3); ``blocked`` if one exists but failed."""

    def __init__(self, rule_id: str, effective_date: date, *, blocked: bool) -> None:
        """Keep what was asked for and why it cannot be served."""
        reason = "blocked by failing test cases" if blocked else "no rule version for this date"
        super().__init__(f"{rule_id} on {effective_date.isoformat()}: {reason}")
        self.rule_id = rule_id
        self.effective_date = effective_date
        self.blocked = blocked


@dataclass(frozen=True, slots=True)
class BlockedRule:
    """A version whose own worked cases fail, and the first case that did."""

    rule: SalaryTaxRule
    case: WorkedCase
    got: Decimal | str


class RuleRegistry:
    """Built once per process; immutable afterwards."""

    def __init__(self, rules: Iterable[SalaryTaxRule] = RULES) -> None:
        """Run every version's cases and sort the versions into active and blocked."""
        self._active: list[SalaryTaxRule] = []
        self._blocked: list[BlockedRule] = []
        seen: set[tuple[str, str]] = set()
        for rule in rules:
            key = (rule.rule_id, rule.version)
            if key in seen:
                raise ValueError(f"{rule.rule_id} {rule.version} is registered twice")
            seen.add(key)
            failures = rule.failing_cases()
            if failures:
                case, got = failures[0]
                self._blocked.append(BlockedRule(rule, case, got))
            else:
                self._active.append(rule)

    @property
    def active(self) -> tuple[SalaryTaxRule, ...]:
        """Versions that passed their cases."""
        return tuple(self._active)

    @property
    def blocked(self) -> tuple[BlockedRule, ...]:
        """Versions that failed their cases, to be reported and never run."""
        return tuple(self._blocked)

    def select(self, rule_id: str, effective_date: date) -> SalaryTaxRule:
        """The version in force on the date (FR-TAX-02), or ``RuleUnavailableError``."""
        for rule in self._active:
            if rule.rule_id == rule_id and rule.in_force_on(effective_date):
                return rule
        blocked = any(
            b.rule.rule_id == rule_id and b.rule.in_force_on(effective_date) for b in self._blocked
        )
        raise RuleUnavailableError(rule_id, effective_date, blocked=blocked)

    def tax_years(self, rule_id: str) -> tuple[int, ...]:
        """The tax years an active version of the rule covers, oldest first."""
        return tuple(sorted(r.tax_year for r in self._active if r.rule_id == rule_id))
