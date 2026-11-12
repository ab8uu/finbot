from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from finbot.services.reasoning.rule_registry import RuleRegistry, RuleUnavailableError
from finbot.services.reasoning.rules.base import SalaryTaxRule, WorkedCase
from finbot.services.reasoning.rules.salary_tax_ty2026_v1 import RULE as TY2026
from finbot.services.reasoning.rules.salary_tax_ty2027_v1 import RULE as TY2027


def _broken(rule: SalaryTaxRule) -> SalaryTaxRule:
    values = {f: getattr(rule, f) for f in rule.__dataclass_fields__}
    values["cases"] = (WorkedCase(Decimal(3_600_000), Decimal(1), "deliberately wrong"),)
    return SalaryTaxRule(**values)


@pytest.mark.parametrize(
    ("day", "version"),
    [
        (date(2022, 7, 1), "ty2023_v1"),
        (date(2024, 6, 30), "ty2024_v1"),
        (date(2024, 7, 1), "ty2025_v1"),
        (date(2025, 7, 1), "ty2026_v1"),
        (date(2026, 6, 30), "ty2026_v1"),
        (date(2026, 7, 1), "ty2027_v1"),
    ],
)
def test_the_version_in_force_on_the_date_is_selected(day: date, version: str) -> None:
    assert RuleRegistry().select("salary_tax", day).version == version


@pytest.mark.parametrize("day", [date(2022, 6, 30), date(2027, 7, 1)])
def test_a_date_no_version_covers_is_declined(day: date) -> None:
    with pytest.raises(RuleUnavailableError) as declined:
        RuleRegistry().select("salary_tax", day)

    assert not declined.value.blocked


def test_a_version_failing_its_cases_is_blocked_and_never_replaced_by_a_neighbour() -> None:
    registry = RuleRegistry([_broken(TY2026), TY2027])

    with pytest.raises(RuleUnavailableError) as declined:
        registry.select("salary_tax", date(2026, 6, 30))

    assert declined.value.blocked
    (blocked,) = registry.blocked
    assert (blocked.rule.version, blocked.got) == ("ty2026_v1", Decimal("466000.00"))
    assert registry.select("salary_tax", date(2027, 6, 30)).version == "ty2027_v1"
    assert registry.tax_years("salary_tax") == (2027,)


def test_the_shipped_rules_all_pass() -> None:
    registry = RuleRegistry()

    assert registry.blocked == ()
    assert registry.tax_years("salary_tax") == (2023, 2024, 2025, 2026, 2027)


def test_a_version_registered_twice_is_refused() -> None:
    with pytest.raises(ValueError, match="twice"):
        RuleRegistry([TY2027, TY2027])
