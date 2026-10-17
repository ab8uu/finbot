"""The demo fixtures drive M2-M6 tests and the Playwright run, so they are tested too.

These checks read only the committed files - never the generator - so they also
catch a fixture edited by hand into an inconsistent state.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "demo"
CNIC_SHAPE = re.compile(r"\b\d{5}-\d{7}-\d\b")
NTN_SHAPE = re.compile(r"(?<![\d-])\d{7}-\d(?![\d-])")
IBAN_SHAPE = re.compile(r"\bPK\d{2}[A-Z0-9]{20}\b")
FILE_SIGNATURES = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff"}
IBAN_VALID_REMAINDER = 1
IBAN_MODULUS = 97


def _json(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return loaded


def _statement_rows() -> list[dict[str, str]]:
    manifest = _json("manifest.json")
    path = FIXTURES / manifest["bank_statement"]["file"]
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _parse_amount(text: str) -> Decimal:
    return Decimal(text.replace(",", ""))


def _salary_credits() -> list[dict[str, str]]:
    return [row for row in _statement_rows() if row["Category"] == "Salary"]


def _all_fixture_text() -> str:
    parts = [path.read_text(encoding="utf-8") for path in FIXTURES.rglob("*.json")]
    parts.extend(path.read_text(encoding="utf-8") for path in FIXTURES.rglob("*.csv"))
    return "\n".join(parts)


def _iban_checksum_is_valid(iban: str) -> bool:
    rearranged = iban[4:] + iban[:4]
    digits = "".join(str(int(char, 36)) for char in rearranged)
    return int(digits) % IBAN_MODULUS == IBAN_VALID_REMAINDER


def test_manifest_declares_fixtures_synthetic() -> None:
    assert _json("manifest.json")["synthetic"] is True


@pytest.mark.parametrize(
    "variant", _json("manifest.json")["salary_certificate"]["variants"], ids=lambda v: v["language"]
)
def test_certificate_variant_file_exists_with_correct_signature(variant: dict[str, str]) -> None:
    path = FIXTURES / variant["file"]

    signature = FILE_SIGNATURES[path.suffix]

    assert path.read_bytes().startswith(signature)


def test_certificate_variants_cover_all_three_languages() -> None:
    variants = _json("manifest.json")["salary_certificate"]["variants"]

    assert {variant["language"] for variant in variants} == {"EN", "UR", "ROMAN_UR"}


def test_every_cnic_shaped_number_uses_unassigned_province_code() -> None:
    cnics = CNIC_SHAPE.findall(_all_fixture_text())

    assert cnics
    assert all(cnic.startswith("0") for cnic in cnics)


def test_every_ntn_shaped_number_starts_with_zero() -> None:
    ntns = NTN_SHAPE.findall(_all_fixture_text())

    assert ntns
    assert all(ntn.startswith("0") for ntn in ntns)


def test_every_iban_fails_the_iso_13616_checksum() -> None:
    ibans = IBAN_SHAPE.findall(_all_fixture_text())

    assert ibans
    assert not any(_iban_checksum_is_valid(iban) for iban in ibans)


def test_every_email_uses_reserved_test_domain() -> None:
    emails = re.findall(r"[\w.+-]+@[\w.-]+", _all_fixture_text())

    assert all(email.endswith(".test") for email in emails)


def test_statement_amounts_all_parse_as_decimal() -> None:
    try:
        amounts = [_parse_amount(row["Amount (PKR)"]) for row in _statement_rows()]
    except InvalidOperation:
        pytest.fail("an amount is not a valid decimal")

    assert all(amount == amount.quantize(Decimal("0.01")) for amount in amounts)


def test_statement_dates_all_fall_in_the_tax_year() -> None:
    dates = [
        date(*reversed([int(part) for part in row["Transaction Date"].split("/")]))
        for row in _statement_rows()
    ]

    assert all(date(2025, 7, 1) <= day <= date(2026, 6, 30) for day in dates)


def test_planted_missing_month_has_no_salary_credit() -> None:
    planted = _json("manifest.json")["bank_statement"]["planted_discrepancies"]
    missing = next(item["month"] for item in planted if item["finding_type"] == "MISSING")

    references = {row["Reference"] for row in _salary_credits()}

    assert f"SAL-{missing}" not in references


def test_planted_duplicate_month_is_credited_twice() -> None:
    planted = _json("manifest.json")["bank_statement"]["planted_discrepancies"]
    duplicated = next(item["month"] for item in planted if item["finding_type"] == "DUPLICATE")

    counts = Counter(row["Reference"] for row in _salary_credits())

    assert counts[f"SAL-{duplicated}"] == 2


def test_planted_short_payment_differs_from_certified_net() -> None:
    planted = _json("manifest.json")["bank_statement"]["planted_discrepancies"]
    short = next(item for item in planted if item["finding_type"] == "INCONSISTENT_AMOUNT")
    row = next(row for row in _salary_credits() if row["Reference"] == f"SAL-{short['month']}")

    credited = _parse_amount(row["Amount (PKR)"])

    assert credited == Decimal(short["credited"]) != Decimal(short["certified_net"])


def test_unplanted_salary_credits_equal_certified_net() -> None:
    manifest = _json("manifest.json")
    certified = {m["month"]: Decimal(m["net"]) for m in manifest["salary_certificate"]["monthly"]}
    planted_months = {
        item.get("month") for item in manifest["bank_statement"]["planted_discrepancies"]
    }

    mismatches = [
        row["Reference"]
        for row in _salary_credits()
        if row["Reference"][4:] not in planted_months
        and _parse_amount(row["Amount (PKR)"]) != certified[row["Reference"][4:]]
    ]

    assert mismatches == []


def test_name_variation_appears_only_on_the_bank_side() -> None:
    planted = _json("manifest.json")["bank_statement"]["planted_discrepancies"]
    variation = next(item for item in planted if item["finding_type"].startswith("NAME_"))

    counterparties = {row["Counterparty"] for row in _salary_credits()}

    assert counterparties == {variation["statement_name"]}


def test_certificate_totals_equal_sum_of_months() -> None:
    certificate = _json("manifest.json")["salary_certificate"]
    total_tax = sum(Decimal(month["tax"]) for month in certificate["monthly"])

    assert total_tax == Decimal(certificate["ground_truth"]["total_tax_deducted"])


def test_low_confidence_field_has_a_recorded_source_region() -> None:
    certificate = _json("manifest.json")["salary_certificate"]
    field = certificate["low_confidence_field"]

    assert all(field in regions for regions in certificate["source_regions_px"].values())


@pytest.mark.parametrize(
    "sample", _json("pii_samples.json")["samples"], ids=lambda s: s["language"]
)
def test_pii_sample_contains_every_listed_identifier(sample: dict[str, Any]) -> None:
    missing = [
        item["value"] for item in sample["identifiers"] if item["value"] not in sample["text"]
    ]

    assert missing == []


def test_pii_samples_cover_all_three_languages() -> None:
    languages = {sample["language"] for sample in _json("pii_samples.json")["samples"]}

    assert languages == {"EN", "UR", "ROMAN_UR"}


def test_supported_question_has_all_three_language_variants() -> None:
    variants = _json("questions.json")["supported"]["variants"]

    assert set(variants) == {"EN", "UR", "ROMAN_UR"}


def test_expected_citations_exist_in_the_corpus() -> None:
    corpus_ids = {p["provision_id"] for p in _json("corpus/provisions.json")["provisions"]}

    expected = set(_json("questions.json")["supported"]["expected_provisions"])

    assert expected <= corpus_ids


def test_corpus_records_cite_a_declared_source() -> None:
    corpus = _json("corpus/provisions.json")

    undeclared = [
        p["provision_id"] for p in corpus["provisions"] if p["source_key"] not in corpus["sources"]
    ]

    assert undeclared == []


def test_salary_rate_versions_are_contiguous_and_do_not_overlap() -> None:
    provisions = {p["provision_id"]: p for p in _json("corpus/provisions.json")["provisions"]}
    older = provisions["ITO2001-SCH1-P1-DIV1-CL2-TY2026"]
    newer = provisions["ITO2001-SCH1-P1-DIV1-CL2-TY2027"]

    gap = date.fromisoformat(newer["effective_from"]) - date.fromisoformat(older["effective_to"])

    assert gap.days == 1


@pytest.mark.parametrize(
    "expected", _json("manifest.json")["calculation"]["expected"], ids=lambda e: str(e["tax_year"])
)
def test_expected_calculation_date_falls_inside_its_provision_window(
    expected: dict[str, str],
) -> None:
    provisions = {p["provision_id"]: p for p in _json("corpus/provisions.json")["provisions"]}
    provision = provisions[expected["provision_id"]]
    effective = date.fromisoformat(expected["effective_date"])

    upper = provision["effective_to"]

    assert date.fromisoformat(provision["effective_from"]) <= effective
    assert upper is None or effective <= date.fromisoformat(upper)


def test_demo_calculation_differs_between_the_two_tax_years() -> None:
    expected = _json("manifest.json")["calculation"]["expected"]

    assert len({Decimal(item["expected_tax"]) for item in expected}) == len(expected)


def test_demo_provisions_are_word_for_word_the_knowledge_base_versions() -> None:
    corpus_file = FIXTURES.parents[2] / "corpus" / "income_tax_ordinance_2001.json"
    knowledge_base = json.loads(corpus_file.read_text(encoding="utf-8"))
    versions = {
        version["version_id"]: version
        for provision in knowledge_base["provisions"]
        for version in provision["versions"]
    }

    for demo in _json("corpus/provisions.json")["provisions"]:
        version = versions[demo["provision_id"]]
        assert (demo["text"], demo["section_ref"]) == (version["text"], version["section_ref"])
        assert (demo["effective_from"], demo["effective_to"]) == (
            version["effective_from"],
            version["effective_to"],
        )
