"""FR-DOC-01: each document kind's fields and its consistency rules."""

from __future__ import annotations

import pytest

from finbot.domain.document_kinds import (
    BANK_STATEMENT,
    INVOICE,
    INVOICE_ITEMS,
    KINDS,
    WITHHOLDING_CERTIFICATE,
    kind_of,
)
from finbot.domain.enums import DocumentType
from finbot.domain.models.extracted_field import ValidationIssue

TAX_YEAR = 2026


def _codes(issues: dict[str, tuple[ValidationIssue, ...]]) -> dict[str, list[str]]:
    return {name: [issue.code for issue in found] for name, found in issues.items()}


def test_every_document_type_has_a_kind() -> None:
    assert set(KINDS) == set(DocumentType)
    for document_type in DocumentType:
        assert kind_of(document_type).document_type is document_type


@pytest.mark.parametrize("document_type", list(DocumentType))
def test_field_names_are_unique(document_type: DocumentType) -> None:
    names = [spec.name for spec in kind_of(document_type).field_specs(TAX_YEAR)]

    assert len(names) == len(set(names))


def test_item_cells_are_named_by_row_and_column_and_optional() -> None:
    spec = INVOICE.spec_for("items.03.amount", TAX_YEAR)

    assert INVOICE_ITEMS.row_field(3, "amount") == "items.03.amount"
    assert spec is not None
    assert not spec.required
    assert INVOICE.spec_for("items.41.amount", TAX_YEAR) is None


def test_a_consistent_withholding_certificate_has_no_warnings() -> None:
    values = {
        "gross_amount": "500000.00",
        "tax_deducted": "50000.00",
        "tax_year": "2026",
        "payment_date": "2025-12-15",
    }

    assert WITHHOLDING_CERTIFICATE.check_consistency(values, TAX_YEAR) == {}


def test_withholding_rules_flag_tax_above_gross_and_the_wrong_year() -> None:
    values = {
        "gross_amount": "50000.00",
        "tax_deducted": "60000.00",
        "tax_year": "2025",
        "payment_date": "2026-07-02",
    }

    assert _codes(WITHHOLDING_CERTIFICATE.check_consistency(values, TAX_YEAR)) == {
        "tax_deducted": ["tax_exceeds_gross"],
        "tax_year": ["tax_year_mismatch"],
        "payment_date": ["date_outside_tax_year"],
    }


def test_a_consistent_invoice_has_no_warnings() -> None:
    values = {
        "items.01.quantity": "2",
        "items.01.unit_price": "1500.00",
        "items.01.amount": "3000.00",
        "items.02.amount": "2000.00",
        "total_excl_tax": "5000.00",
        "total_sales_tax": "900.00",
        "total_amount": "5900.00",
        "invoice_date": "2026-03-01",
    }

    assert INVOICE.check_consistency(values, TAX_YEAR) == {}


def test_invoice_rules_flag_each_arithmetic_error() -> None:
    values = {
        "items.01.quantity": "2",
        "items.01.unit_price": "1500.00",
        "items.01.amount": "3500.00",
        "total_excl_tax": "3000.00",
        "total_sales_tax": "540.00",
        "total_amount": "3600.00",
    }

    assert _codes(INVOICE.check_consistency(values, TAX_YEAR)) == {
        "items.01.amount": ["amount_not_quantity_times_price"],
        "total_excl_tax": ["items_sum_mismatch"],
        "total_amount": ["total_mismatch"],
    }


def test_statement_rows_are_numbered_to_sort_as_numbers() -> None:
    assert BANK_STATEMENT.table is not None
    assert BANK_STATEMENT.table.row_field(7, "balance") == "transactions.007.balance"
    assert INVOICE_ITEMS.row_field(7, "amount") == "items.07.amount"


def test_each_statement_balance_must_follow_from_the_one_before() -> None:
    values = {
        "opening_balance": "1000.00",
        "transactions.001.debit": "200.00",
        "transactions.001.balance": "800.00",
        "transactions.002.credit": "500.00",
        "transactions.002.balance": "1400.00",
        "closing_balance": "1300.00",
    }

    assert _codes(BANK_STATEMENT.check_consistency(values, TAX_YEAR)) == {
        "transactions.002.balance": ["balance_mismatch"],
        "closing_balance": ["balance_mismatch"],
    }


def test_a_consistent_statement_has_no_warnings() -> None:
    values = {
        "opening_balance": "1000.00",
        "transactions.001.debit": "200.00",
        "transactions.001.balance": "800.00",
        "transactions.002.credit": "500.00",
        "transactions.002.balance": "1300.00",
        "closing_balance": "1300.00",
    }

    assert BANK_STATEMENT.check_consistency(values, TAX_YEAR) == {}
