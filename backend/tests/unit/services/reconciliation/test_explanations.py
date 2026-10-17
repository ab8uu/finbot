"""FR-REC-05 and NFR-REL-06: templated, neutral explanations built from the evidence."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from finbot.domain.enums import MatchMethod
from finbot.services.reconciliation import explanations
from finbot.services.reconciliation.certificate_figures import certificate_figures
from tests.unit.services.reconciliation.builders import DOCUMENT_ID

ALL_TEXTS = (
    explanations.missing("2025-11", Decimal("261166.00"), (date(2025, 11, 15), date(2025, 12, 14))),
    explanations.inconsistent_amount(
        "2026-03",
        Decimal("261166.00"),
        Decimal("271166.00"),
        date(2026, 3, 28),
        method=MatchMethod.SEMANTIC,
        score=0.8,
    ),
    explanations.duplicate(Decimal("261166.00"), date(2026, 1, 28), 2, same_reference=False),
    explanations.totals_disagree("total tax deducted", 2026, Decimal(1), Decimal(2)),
    explanations.total_not_sum("total net pay", Decimal(1), Decimal(2)),
    explanations.unlisted_credit(Decimal(50000), date(2025, 12, 20)),
    explanations.unusual_amount(Decimal(900000), date(2026, 6, 28), Decimal(261666)),
)


def test_amounts_are_written_with_separators_and_paisa() -> None:
    assert explanations.money(Decimal("-14250.5")) == "Rs -14,250.50"


def test_months_and_days_are_written_out() -> None:
    assert (explanations.month_name("2025-11"), explanations.day(date(2026, 3, 8))) == (
        "November 2025",
        "8 Mar 2026",
    )


def test_every_explanation_is_neutral_and_asks_for_review() -> None:
    assert all(
        text is not None
        and text.startswith(explanations.PREFIX)
        and text.endswith(explanations.SUFFIX)
        for text in ALL_TEXTS
    )


def test_a_credit_above_the_certified_amount_says_more() -> None:
    assert "Rs 10,000.00 more than" in str(ALL_TEXTS[1])


def test_a_missing_month_without_an_amount_has_no_explanation() -> None:
    assert explanations.missing("2025-11", None, (date(2025, 11, 15), date(2025, 12, 14))) is None


def test_certificate_figures_skip_values_that_are_absent_or_unreadable() -> None:
    figures = certificate_figures(
        DOCUMENT_ID,
        2026,
        {"total_net_paid": "not money", "monthly.2025-07.net_paid": "261166.00"},
    )

    assert (
        figures.totals["total_net_paid"],
        figures.monthly["2025-07"]["net_paid"],
        figures.employer,
    ) == (None, Decimal("261166.00"), "")
