from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from uuid import UUID

from finbot.domain.field_values import ValueFormatError, parse_money
from finbot.domain.salary_certificate import (
    GROSS,
    NET,
    TAX,
    TOTAL_GROSS,
    TOTAL_NET,
    TOTAL_TAX,
    monthly_field,
    tax_year_periods,
)
from finbot.services.reconciliation.matching import ExpectedEntry, entry_ref

EMPLOYER_FIELD = "employer_name"
MONTHLY_COLUMNS = (GROSS, TAX, NET)
TOTALS = {TOTAL_GROSS: GROSS, TOTAL_TAX: TAX, TOTAL_NET: NET}
FIELD_LABELS = {
    TOTAL_GROSS: "total gross salary",
    TOTAL_TAX: "total tax deducted",
    TOTAL_NET: "total net pay",
    GROSS: "gross salary",
    TAX: "tax deducted",
    NET: "net pay",
}


@dataclass(frozen=True, slots=True)
class CertificateFigures:
    document_id: UUID
    tax_year: int
    employer: str
    totals: Mapping[str, Decimal | None]
    monthly: Mapping[str, Mapping[str, Decimal | None]]

    def entries(self) -> tuple[ExpectedEntry, ...]:
        return tuple(
            ExpectedEntry(
                ref=entry_ref(self.document_id, period),
                document_id=self.document_id,
                period=period,
                party=self.employer,
                expected_amount=self.monthly[period][NET],
            )
            for period in tax_year_periods(self.tax_year)
        )


def certificate_figures(
    document_id: UUID, tax_year: int, values: Mapping[str, str]
) -> CertificateFigures:

    def amount(field_name: str) -> Decimal | None:
        text = values.get(field_name)
        if text is None:
            return None
        try:
            return parse_money(text)
        except (ValueFormatError, InvalidOperation):
            return None

    return CertificateFigures(
        document_id=document_id,
        tax_year=tax_year,
        employer=values.get(EMPLOYER_FIELD, ""),
        totals={total: amount(total) for total in TOTALS},
        monthly={
            period: {column: amount(monthly_field(period, column)) for column in MONTHLY_COLUMNS}
            for period in tax_year_periods(tax_year)
        },
    )
