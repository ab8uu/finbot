from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from finbot.domain.enums import EffectiveDateSource
from finbot.domain.tax_year import (
    FIRST_TAX_YEAR,
    EffectiveDate,
    InvalidTaxYearError,
    pakistan_date,
    resolve_effective_date,
    tax_year_end,
    tax_year_of,
    tax_year_start,
)

TODAY = date(2026, 10, 17)
days = st.dates(min_value=date(2003, 1, 1), max_value=date(2100, 12, 31))


@pytest.mark.parametrize(
    ("day", "tax_year"),
    [
        (date(2025, 7, 1), 2026),
        (date(2026, 6, 30), 2026),
        (date(2026, 7, 1), 2027),
        (date(2026, 10, 17), 2027),
        (date(2027, 1, 1), 2027),
    ],
)
def test_a_tax_year_runs_from_july_to_june_and_is_named_for_its_end(
    day: date, tax_year: int
) -> None:
    assert tax_year_of(day) == tax_year


def test_tax_year_2026_is_1_july_2025_to_30_june_2026() -> None:
    assert (tax_year_start(2026), tax_year_end(2026)) == (date(2025, 7, 1), date(2026, 6, 30))


@given(days)
def test_every_date_lies_inside_its_own_tax_year(day: date) -> None:
    year = tax_year_of(day)
    assert tax_year_start(year) <= day <= tax_year_end(year)


@given(st.integers(min_value=FIRST_TAX_YEAR + 1, max_value=2100))
def test_consecutive_tax_years_meet_without_a_gap(year: int) -> None:
    assert tax_year_start(year) == tax_year_end(year - 1) + timedelta(days=1)


@pytest.mark.parametrize("year", [FIRST_TAX_YEAR - 1, 0, -2026, 10_000])
def test_a_year_outside_the_ordinance_is_refused(year: int) -> None:
    with pytest.raises(InvalidTaxYearError):
        tax_year_end(year)


def test_a_record_date_wins_over_every_tax_year() -> None:
    resolved = resolve_effective_date(
        today=TODAY,
        record_date=date(2026, 3, 15),
        selected_tax_year=2027,
        document_tax_year=2027,
    )

    assert resolved == EffectiveDate(date(2026, 3, 15), EffectiveDateSource.TRANSACTION_DATE)


def test_a_selected_tax_year_wins_over_the_documents_and_resolves_to_its_last_day() -> None:
    resolved = resolve_effective_date(today=TODAY, selected_tax_year=2026, document_tax_year=2027)

    assert resolved == EffectiveDate(date(2026, 6, 30), EffectiveDateSource.SELECTED_TAX_YEAR)


def test_the_documents_tax_year_is_used_when_none_was_selected() -> None:
    resolved = resolve_effective_date(today=TODAY, document_tax_year=2026)

    assert resolved == EffectiveDate(date(2026, 6, 30), EffectiveDateSource.DOCUMENT_TAX_YEAR)


def test_otherwise_the_current_tax_year_is_used() -> None:
    resolved = resolve_effective_date(today=TODAY)

    assert resolved == EffectiveDate(date(2027, 6, 30), EffectiveDateSource.CURRENT_TAX_YEAR)
    assert resolved.tax_year == 2027


@given(
    today=days,
    record_date=st.none() | days,
    selected=st.none() | st.integers(2003, 2100),
    document=st.none() | st.integers(2003, 2100),
)
def test_the_rule_that_resolves_is_the_first_with_a_value(
    today: date, record_date: date | None, selected: int | None, document: int | None
) -> None:
    resolved = resolve_effective_date(
        today=today, record_date=record_date, selected_tax_year=selected, document_tax_year=document
    )

    expected_source = next(
        source
        for value, source in (
            (record_date, EffectiveDateSource.TRANSACTION_DATE),
            (selected, EffectiveDateSource.SELECTED_TAX_YEAR),
            (document, EffectiveDateSource.DOCUMENT_TAX_YEAR),
            (today, EffectiveDateSource.CURRENT_TAX_YEAR),
        )
        if value is not None
    )
    assert resolved.source is expected_source
    if expected_source is not EffectiveDateSource.TRANSACTION_DATE:
        assert (resolved.value.month, resolved.value.day) == (6, 30)


def test_the_tax_year_turns_over_at_midnight_in_pakistan() -> None:
    assert pakistan_date(datetime(2026, 6, 30, 18, 59, tzinfo=UTC)) == date(2026, 6, 30)
    assert pakistan_date(datetime(2026, 6, 30, 19, 0, tzinfo=UTC)) == date(2026, 7, 1)
