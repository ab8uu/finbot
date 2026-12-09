"""FR-DOC-01 on genuine PaddleOCR output of synthetic scans in three languages.

``scripts/generate_document_kind_fixtures.py`` renders, degrades and reads
the scans. The ``dev`` scans were used while building the extractor and must
read perfectly. The two held-out sets were scored once, after the work they
measure; their known misses are pinned here so a regression shows, and the
extractor is never adjusted to them.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from finbot.application.statement_import_service import statement_csv
from finbot.domain.document_kinds import (
    BANK_STATEMENT,
    INVOICE,
    WITHHOLDING_CERTIFICATE,
    DocumentKind,
)
from finbot.domain.enums import DocumentType, RejectionReason
from finbot.domain.field_values import ValueFormatError, normalize
from finbot.interfaces.ocr_engine import BoundingBox, OcrLine, OcrPage, OcrResult
from finbot.orchestration.nodes.ingestion.classify_document import ClassifyDocument
from finbot.services.document_intelligence.document_classifier import is_kind
from finbot.services.document_intelligence.field_extractor import extract_document
from finbot.services.reconciliation.record_file import read_record_file

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "documents"
KINDS = {
    "withholding_certificate": WITHHOLDING_CERTIFICATE,
    "invoice": INVOICE,
    "bank_statement": BANK_STATEMENT,
}

# (scan, its kind, the fields it is known to miss)
SCANS: tuple[tuple[str, str, frozenset[str]], ...] = (
    ("withholding_certificate_en", "withholding_certificate", frozenset()),
    ("withholding_certificate_roman_ur", "withholding_certificate", frozenset()),
    ("withholding_certificate_ur", "withholding_certificate", frozenset()),
    ("invoice_en", "invoice", frozenset()),
    ("invoice_roman_ur", "invoice", frozenset()),
    ("invoice_ur", "invoice", frozenset()),
    # Held out, set 1 (scored before two fixes it exposed; now reads as below).
    ("holdout_withholding_certificate_en", "withholding_certificate", frozenset()),
    # Urdu "label: value" on one line: the Urdu recogniser drops the Latin value.
    (
        "holdout_withholding_certificate_ur",
        "withholding_certificate",
        frozenset({"*"}),  # every field
    ),
    ("holdout_invoice_en", "invoice", frozenset()),
    ("holdout_invoice_roman_ur", "invoice", frozenset()),
    # Held out, set 2: scored once, untouched.
    (
        "holdout2_withholding_certificate_roman_ur",
        "withholding_certificate",
        frozenset({"withholding_agent_name"}),  # OCR misspells the long name
    ),
    ("holdout2_invoice_en", "invoice", frozenset()),
    ("holdout2_invoice_ur", "invoice", frozenset({"seller_ntn"})),  # bare "NTN" label
    ("bank_statement_en", "bank_statement", frozenset()),
    ("bank_statement_roman_ur", "bank_statement", frozenset()),
    ("bank_statement_ur", "bank_statement", frozenset()),
    ("bank_statement_two_pages_en", "bank_statement", frozenset()),  # rows run on to page 2
    ("holdout_bank_statement_en", "bank_statement", frozenset()),  # held out, scored once
)


@cache
def _truth() -> dict[str, Any]:
    return json.loads((FIXTURES / "truth.json").read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def _scan(name: str) -> OcrResult:
    data = json.loads((FIXTURES / "ocr" / f"{name}.json").read_text(encoding="utf-8"))
    return OcrResult(
        tuple(
            OcrPage(
                page["number"],
                page["width"],
                page["height"],
                tuple(
                    OcrLine(line["text"], line["confidence"], BoundingBox(**line["box"]))
                    for line in page["lines"]
                ),
            )
            for page in data["pages"]
        )
    )


def _wrong(kind: DocumentKind, kind_name: str, scan: OcrResult) -> set[str]:
    specs = {spec.name: spec for spec in kind.field_specs(_truth()["tax_year"])}
    read = {f.spec.name: f.raw_text for f in extract_document(kind, scan, _truth()["tax_year"])}
    wrong = set()
    for name, printed in _truth()[kind_name].items():
        text = read.get(name)
        try:
            same = text is not None and normalize(specs[name].kind, text) == normalize(
                specs[name].kind, printed
            )
        except ValueFormatError:
            same = False
        if not same:
            wrong.add(name)
    return wrong


@pytest.mark.parametrize(("scan", "kind_name", "known_misses"), SCANS, ids=[s[0] for s in SCANS])
def test_each_scan_reads_as_recorded(
    scan: str, kind_name: str, known_misses: frozenset[str]
) -> None:
    kind = KINDS[kind_name]

    expected = set(_truth()[kind_name]) if known_misses == {"*"} else known_misses
    assert _wrong(kind, kind_name, _scan(scan)) == expected


@pytest.mark.parametrize(("scan", "kind_name"), [(s[0], s[1]) for s in SCANS])
def test_each_scan_is_recognised_as_its_own_kind_only(scan: str, kind_name: str) -> None:
    for name, kind in KINDS.items():
        assert is_kind(kind.document_type, _scan(scan)) is (name == kind_name)


@pytest.mark.parametrize(("scan", "kind_name"), [(s[0], s[1]) for s in SCANS])
async def test_an_upload_without_a_kind_is_detected_as_its_kind(scan: str, kind_name: str) -> None:
    state = {
        "detect_type": True,
        "document_type": DocumentType.SALARY_CERTIFICATE,
        "ocr": _scan(scan),
    }

    result = await ClassifyDocument()(state)  # type: ignore[arg-type]

    assert result == {"document_type": KINDS[kind_name].document_type}


async def test_an_upload_without_a_kind_that_matches_none_is_rejected() -> None:
    state = {
        "detect_type": True,
        "document_type": DocumentType.SALARY_CERTIFICATE,
        "ocr": OcrResult(pages=()),
    }

    result = await ClassifyDocument()(state)  # type: ignore[arg-type]

    assert result == {"rejection": RejectionReason.UNSUPPORTED_DOCUMENT_TYPE}


def test_a_scanned_statement_becomes_a_record_file_the_import_reads() -> None:
    fields = extract_document(BANK_STATEMENT, _scan("bank_statement_two_pages_en"), 2026)
    values = {
        f.spec.name: normalize(f.spec.kind, f.raw_text) for f in fields if f.raw_text is not None
    }

    table = read_record_file(statement_csv(values))

    assert len(table.rows) == 12
    assert table.rows[5].cells[1:3] == ("SALARY CREDIT ZARNAB TEXTILE MILLS", "261166.00")
