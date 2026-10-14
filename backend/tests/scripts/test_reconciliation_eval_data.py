"""The synthetic reconciliation set is reproducible and its answer key is consistent."""

from __future__ import annotations

from scripts.reconciliation_eval_data import build_cases, large_statement


def _shape(seed: int) -> list[tuple[int, int]]:
    return [(len(case.records), len(case.answers)) for case in build_cases(6, seed)]


def test_the_same_seed_builds_the_same_set() -> None:
    assert _shape(7) == _shape(7)


def test_a_different_seed_builds_a_different_set() -> None:
    assert _shape(7) != _shape(8)


def test_every_answer_is_a_record_of_the_statement() -> None:
    for case in build_cases(6):
        record_ids = {record.record_id for record in case.records}
        assert all(answer <= record_ids for answer in case.answers.values())


def test_every_answer_is_a_certified_month() -> None:
    for case in build_cases(6):
        months = {entry.ref for entry in case.certificate.entries()}
        assert set(case.answers) <= months


def test_the_performance_statement_has_exactly_the_requested_rows() -> None:
    assert len(large_statement(500).records) == 500
