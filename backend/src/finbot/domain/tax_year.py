from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from finbot.domain.enums import EffectiveDateSource

TAX_YEAR_START_MONTH = 7
PAKISTAN_TIME = timezone(timedelta(hours=5), "PKT")
FIRST_TAX_YEAR = 2003
LAST_TAX_YEAR = 9998


class InvalidTaxYearError(ValueError): ...


def pakistan_date(instant: datetime) -> date:
    return instant.astimezone(PAKISTAN_TIME).date()


def tax_year_of(day: date) -> int:
    return day.year + 1 if day.month >= TAX_YEAR_START_MONTH else day.year


def tax_year_start(tax_year: int) -> date:
    return date(_checked(tax_year) - 1, TAX_YEAR_START_MONTH, 1)


def tax_year_end(tax_year: int) -> date:
    return date(_checked(tax_year), TAX_YEAR_START_MONTH - 1, 30)


@dataclass(frozen=True, slots=True)
class EffectiveDate:
    value: date
    source: EffectiveDateSource

    @property
    def tax_year(self) -> int:
        return tax_year_of(self.value)


def resolve_effective_date(
    *,
    today: date,
    record_date: date | None = None,
    selected_tax_year: int | None = None,
    document_tax_year: int | None = None,
) -> EffectiveDate:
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
