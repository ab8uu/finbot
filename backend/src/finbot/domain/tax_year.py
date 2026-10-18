"""Tax years, and the single date a question about tax law is answered at.

A Pakistani tax year runs from 1 July to 30 June and is named for the
calendar year it ends in (Income Tax Ordinance 2001, section 74(1)): tax
year 2026 is 1 July 2025 to 30 June 2026.

UC-12 A1.1 resolves one effective date, in this order:

1. a transaction or document date, when the question concerns one record,
   because a mid-year SRO may have changed the rule after that date;
2. the tax year the user selected, at its last day;
3. the tax year of the document under discussion, at its last day;
4. the current tax year, at its last day.

The last day is used because it is the date on which a year's liability is
assessed. Which rule produced the date is returned with it, because A1.1
requires both to be shown with the answer and stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from finbot.domain.enums import EffectiveDateSource

TAX_YEAR_START_MONTH = 7
# Pakistan Standard Time, UTC+5 all year (no daylight saving since 2009). A tax year
# turns over at midnight in Pakistan, not at midnight UTC.
PAKISTAN_TIME = timezone(timedelta(hours=5), "PKT")
# The Income Tax Ordinance 2001 took effect for tax year 2003; no earlier year is valid.
FIRST_TAX_YEAR = 2003
LAST_TAX_YEAR = 9998


class InvalidTaxYearError(ValueError):
    """A tax year outside the Ordinance's range was asked for."""


def pakistan_date(instant: datetime) -> date:
    """The calendar date in Pakistan at a timezone-aware instant."""
    return instant.astimezone(PAKISTAN_TIME).date()


def tax_year_of(day: date) -> int:
    """The tax year a date falls in."""
    return day.year + 1 if day.month >= TAX_YEAR_START_MONTH else day.year


def tax_year_start(tax_year: int) -> date:
    """1 July of the previous calendar year."""
    return date(_checked(tax_year) - 1, TAX_YEAR_START_MONTH, 1)


def tax_year_end(tax_year: int) -> date:
    """30 June of the year the tax year is named for."""
    return date(_checked(tax_year), TAX_YEAR_START_MONTH - 1, 30)


@dataclass(frozen=True, slots=True)
class EffectiveDate:
    """The date the law is read at, and which A1.1 rule chose it."""

    value: date
    source: EffectiveDateSource

    @property
    def tax_year(self) -> int:
        """The tax year the date falls in."""
        return tax_year_of(self.value)


def resolve_effective_date(
    *,
    today: date,
    record_date: date | None = None,
    selected_tax_year: int | None = None,
    document_tax_year: int | None = None,
) -> EffectiveDate:
    """Apply UC-12 A1.1's four rules in order; the first that has a value wins."""
    if record_date is not None:
        return EffectiveDate(record_date, EffectiveDateSource.TRANSACTION_DATE)
    if selected_tax_year is not None:
        return EffectiveDate(tax_year_end(selected_tax_year), EffectiveDateSource.SELECTED_TAX_YEAR)
    if document_tax_year is not None:
        return EffectiveDate(tax_year_end(document_tax_year), EffectiveDateSource.DOCUMENT_TAX_YEAR)
    return EffectiveDate(tax_year_end(tax_year_of(today)), EffectiveDateSource.CURRENT_TAX_YEAR)


def _checked(tax_year: int) -> int:
    if not FIRST_TAX_YEAR <= tax_year <= LAST_TAX_YEAR:
        raise InvalidTaxYearError(
            f"tax year {tax_year} is outside {FIRST_TAX_YEAR}-{LAST_TAX_YEAR}"
        )
    return tax_year
