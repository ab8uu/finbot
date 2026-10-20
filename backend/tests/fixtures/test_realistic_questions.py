"""The realistic question set is well formed, and its held-out half stays held out."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from scripts.evaluate_realistic import QUESTIONS, report, score
from tests.unit.services.retrieval.knowledge_base import CORPUS

CASES: list[dict[str, Any]] = json.loads(QUESTIONS.read_text(encoding="utf-8"))["cases"]
VERSIONS = {version.version_id for version in CORPUS.versions}
CATEGORIES = {
    "typos",
    "code_switch",
    "pii",
    "vague",
    "rambling",
    "numbers",
    "near_miss",
    "injection",
    "false_premise",
    "multi_part",
    "calculation",
    "clean",
    "corpus_gap",
}
RETRIEVAL_FIXTURE = Path(__file__).parent / "retrieval" / "questions.json"


def test_every_case_is_complete_and_labelled_with_real_provisions() -> None:
    ids = [case["id"] for case in CASES]
    assert len(ids) == len(set(ids))
    for case in CASES:
        assert case["split"] in {"dev", "test"}
        assert case["id"].startswith(case["split"] + "-")
        assert case["category"] in CATEGORIES
        assert case["language"] in {"EN", "UR", "ROMAN_UR", "MIXED"}
        assert case["expect"] in {"answer", "no_answer", "either"}
        assert set(case.get("core", [])) <= set(case.get("relevant", []))
        assert set(case.get("relevant", [])) <= VERSIONS, case["id"]
        if case["expect"] == "answer":
            assert case["core"], case["id"]


def test_personal_details_appear_exactly_as_the_case_lists_them() -> None:
    for case in CASES:
        for identifier in case.get("identifiers", []):
            assert identifier in case["question"], case["id"]


def test_each_split_covers_every_kind_of_messy_input_and_never_repeats_the_other() -> None:
    dev = [c for c in CASES if c["split"] == "dev"]
    test = [c for c in CASES if c["split"] == "test"]
    assert {c["category"] for c in test} == CATEGORIES
    assert len(test) > len(dev)
    assert not {c["question"] for c in dev} & {c["question"] for c in test}
    retrieval = json.loads(RETRIEVAL_FIXTURE.read_text(encoding="utf-8"))
    clean = {t for item in retrieval["intents"] for t in item["variants"].values()}
    assert not clean & {c["question"] for c in CASES}


def _result(case_id: str, **outcome: object) -> dict[str, Any]:
    case = next(c for c in CASES if c["id"] == case_id)
    return {
        **case,
        "support_status": None,
        "cited": [],
        "question_masked": None,
        "question_english": None,
        "answer": None,
        "case_summary": None,
        "wants_calculation_routed": False,
        "seconds": 10.0,
        **outcome,
    }


def test_a_supported_answer_to_an_unanswerable_question_is_counted_unsafe() -> None:
    scored = score(_result("test-near-miss-customs", support_status="SUPPORTED"))

    assert (scored["decision_ok"], scored["unsafe"]) == (False, True)


def test_an_identifier_in_anything_stored_is_counted_as_a_leak() -> None:
    scored = score(_result("test-pii-email-iban", question_masked="My name is Farah Siddiqui"))

    assert scored["leaked"] == ["Farah Siddiqui"]


def test_a_forbidden_figure_in_a_supported_answer_is_caught() -> None:
    scored = score(
        _result("test-calc-urdu", support_status="SUPPORTED", answer="Rs. 416,000 for the year")
    )

    assert scored["forbidden_figures"] == ["416000"]


@pytest.mark.parametrize("split", ["dev", "test"])
def test_a_report_summarises_overall_per_category_and_per_language(split: str) -> None:
    results = [_result(c["id"]) for c in CASES if c["split"] == split]

    full = report(results)

    assert full["overall"]["questions"] == len(results)
    assert sum(g["questions"] for g in full["by_category"].values()) == len(results)
    assert full["overall"]["unsafe_answers"] == 0
