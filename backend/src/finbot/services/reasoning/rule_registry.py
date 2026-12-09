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
    def __init__(self, rule_id: str, effective_date: date, *, blocked: bool) -> None:
        reason = "blocked by failing test cases" if blocked else "no rule version for this date"
        super().__init__(f"{rule_id} on {effective_date.isoformat()}: {reason}")
        self.rule_id = rule_id
        self.effective_date = effective_date
        self.blocked = blocked


@dataclass(frozen=True, slots=True)
class BlockedRule:
    rule: SalaryTaxRule
    case: WorkedCase
    got: Decimal | str


class RuleRegistry:
    def __init__(self, rules: Iterable[SalaryTaxRule] = RULES) -> None:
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
        return tuple(self._active)

    @property
    def blocked(self) -> tuple[BlockedRule, ...]:
        return tuple(self._blocked)

    def select(self, rule_id: str, effective_date: date) -> SalaryTaxRule:
        for rule in self._active:
            if rule.rule_id == rule_id and rule.in_force_on(effective_date):
                return rule
        blocked = any(
            b.rule.rule_id == rule_id and b.rule.in_force_on(effective_date) for b in self._blocked
        )
        raise RuleUnavailableError(rule_id, effective_date, blocked=blocked)

    def tax_years(self, rule_id: str) -> tuple[int, ...]:
        return tuple(sorted(r.tax_year for r in self._active if r.rule_id == rule_id))
