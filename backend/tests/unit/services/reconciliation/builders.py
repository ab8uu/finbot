"""Small, explicit builders for the reconciliation unit tests."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from finbot.domain.salary_certificate import monthly_field, tax_year_periods
from finbot.services.reconciliation.certificate_figures import CertificateFigures
from finbot.services.reconciliation.certificate_figures import certificate_figures as figures
from finbot.services.reconciliation.column_mapper import suggest_mapping
from finbot.services.reconciliation.matching import (
    CandidatePair,
    CandidateRecord,
    ExpectedCredit,
    entry_ref,
)
from finbot.services.reconciliation.record_file import read_record_file
from finbot.services.reconciliation.record_rows import validate_rows

DEMO = Path(__file__).resolve().parents[3] / "fixtures" / "demo"
EMPLOYER = "Zarnab Textile Mills (Private) Limited"
STATEMENT_NAME = "ZARNAB TEXTILE MILLS PVT LTD"
NET = Decimal("261166.00")
IMPORT_ID = UUID("00000000-0000-4000-8000-000000000001")
DOCUMENT_ID = UUID("00000000-0000-4000-8000-0000000000d0")


def entry(
    period: str = "2025-07",
    expected: Decimal | None = NET,
    employer: str = EMPLOYER,
    document_id: UUID = DOCUMENT_ID,
) -> ExpectedCredit:
    return ExpectedCredit(entry_ref(document_id, period), document_id, period, employer, expected)


def record(
    *,
    on: date = date(2025, 7, 28),
    amount: Decimal = NET,
    description: str = f"SALARY CREDIT {STATEMENT_NAME}",
    counterparty: str | None = STATEMENT_NAME,
    reference: str | None = None,
    row_number: int = 2,
) -> CandidateRecord:
    return CandidateRecord(
        uuid4(), IMPORT_ID, row_number, on, amount, description, counterparty, reference
    )


def pair(left: ExpectedCredit | None = None, right: CandidateRecord | None = None) -> CandidatePair:
    return CandidatePair(left or entry(), right or record())


def certificate(
    *,
    tax_year: int = 2026,
    nets: dict[str, str | None] | None = None,
    totals: dict[str, str] | None = None,
    document_id: UUID = DOCUMENT_ID,
    employer: str = EMPLOYER,
) -> CertificateFigures:
    """A certificate paying NET every month unless ``nets`` says otherwise (None: unreadable)."""
    values = {"employer_name": employer, **(totals or {})}
    for period in tax_year_periods(tax_year):
        net = (nets or {}).get(period, str(NET))
        if net is not None:
            values[monthly_field(period, "net_paid")] = net
    return figures(document_id, tax_year, values)


def demo_certificate() -> CertificateFigures:
    """The demo certificate exactly as its ground truth states it."""
    manifest = json.loads((DEMO / "manifest.json").read_text(encoding="utf-8"))
    certificate_data = manifest["salary_certificate"]
    values = dict(certificate_data["ground_truth"])
    for month in certificate_data["monthly"]:
        for column, key in (
            ("gross_salary", "gross"),
            ("tax_deducted", "tax"),
            ("net_paid", "net"),
        ):
            values[monthly_field(month["month"], column)] = month[key]
    return figures(DOCUMENT_ID, 2026, values)


def demo_records() -> list[CandidateRecord]:
    """The demo bank statement, read and validated as an import would."""
    table = read_record_file((DEMO / "transactions" / "bank_statement_ty2026.csv").read_bytes())
    mapping = suggest_mapping(table.headers, [row.cells for row in table.rows])
    verdicts = validate_rows(table.headers, table.rows, mapping)
    return [
        CandidateRecord(
            uuid4(),
            IMPORT_ID,
            parsed.row_number,
            parsed.record_date,
            parsed.amount,
            parsed.description,
            parsed.counterparty,
            parsed.reference,
        )
        for parsed in verdicts.accepted
    ]
