from __future__ import annotations

import copy
import json
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from finbot.services.retrieval.corpus import CorpusError, load_corpus

CORPUS_FILE = Path(__file__).resolve().parents[4] / "corpus" / "income_tax_ordinance_2001.json"
RAW = CORPUS_FILE.read_bytes()
DATA: dict[str, Any] = json.loads(RAW)


def _mutated(change: Callable[[dict[str, Any]], None]) -> bytes:
    data = copy.deepcopy(DATA)
    change(data)
    return json.dumps(data).encode("utf-8")


def _provision(data: dict[str, Any], provision_id: str) -> dict[str, Any]:
    return next(p for p in data["provisions"] if p["provision_id"] == provision_id)


def test_the_committed_corpus_loads() -> None:
    corpus = load_corpus(RAW)

    assert (corpus.coverage_start, corpus.coverage_end) == (date(2022, 7, 1), date(2027, 6, 30))
    assert len(corpus.provisions) == 19
    assert len(corpus.versions) == 28
    assert len(corpus.digest) == 64


def test_exactly_one_version_of_each_provision_is_in_force_on_every_covered_date() -> None:
    corpus = load_corpus(RAW)

    for provision in corpus.provisions:
        for day in (
            date(2022, 7, 1),
            date(2023, 7, 1),
            date(2024, 7, 1),
            date(2025, 7, 1),
            date(2026, 6, 30),
            date(2026, 7, 1),
            date(2027, 6, 30),
        ):
            in_force = [v.version_id for v in provision.versions if v.in_force_on(day)]
            # Section 4(4AB), the surcharge, was enacted by the Finance Act, 2024.
            enacted = provision.provision_id != "ITO2001-S4AB" or day >= date(2024, 7, 1)
            assert len(in_force) == (1 if enacted else 0), (provision.provision_id, day, in_force)


def test_the_salary_table_changes_with_each_years_finance_act() -> None:
    corpus = load_corpus(RAW)
    table = next(p for p in corpus.provisions if p.provision_id == "ITO2001-SCH1-P1-DIV1-CL2")

    assert [v.amended_by.title for v in table.versions if v.amended_by is not None] == [
        f"Finance Act, {year}" for year in range(2022, 2027)
    ]
    for old, new in zip(table.versions, table.versions[1:], strict=False):
        assert old.text != new.text
        assert new.supersedes == old.version_id


def test_versions_carry_their_source_url() -> None:
    corpus = load_corpus(RAW)

    assert {v.source_url for v in corpus.versions} == {
        source["url"] for source in DATA["sources"].values()
    }


def test_the_digest_follows_the_bytes() -> None:
    assert load_corpus(RAW).digest == load_corpus(RAW).digest
    assert load_corpus(RAW + b"\n").digest != load_corpus(RAW).digest


def _overlap(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-SCH1-P1-DIV1-CL2")["versions"][1]["effective_from"] = "2026-06-30"


def _gap(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-SCH1-P1-DIV1-CL2")["versions"][1]["effective_from"] = "2026-07-02"


def _wrong_supersedes(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-SCH1-P1-DIV1-CL2")["versions"][1]["supersedes"] = "ITO2001-S12-SALARY"


def _unknown_citation(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-S149")["cites"].append("ITO2001-S999")


def _unknown_topic(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-S12")["topics"] = ["no_such_topic"]


def _unused_topic(data: dict[str, Any]) -> None:
    data["topics"].append({"topic_id": "orphan", "label": "x", "description": "x", "aliases": []})


def _duplicate_version(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-S9")["versions"][0]["version_id"] = "ITO2001-S12-SALARY"


def _outside_coverage(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-S9")["versions"][0]["effective_from"] = "2021-07-01"


def _unverified(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-S9")["versions"][0]["verified_in"] = ["ito_2025_07_31"]


def _unknown_amendment(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-S4AB")["versions"][0]["amended_by"] = "FINANCE-ACT-1999"


def _empty_text(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-S9")["versions"][0]["text"] = "  "


def _self_citation(data: dict[str, Any]) -> None:
    _provision(data, "ITO2001-S9")["cites"] = ["ITO2001-S9"]


def _missing_field(data: dict[str, Any]) -> None:
    del data["coverage"]


@pytest.mark.parametrize(
    "change",
    [
        _overlap,
        _gap,
        _wrong_supersedes,
        _unknown_citation,
        _unknown_topic,
        _unused_topic,
        _duplicate_version,
        _outside_coverage,
        _unverified,
        _unknown_amendment,
        _empty_text,
        _self_citation,
        _missing_field,
    ],
)
def test_a_corpus_that_breaks_a_rule_is_refused(change: Callable[[dict[str, Any]], None]) -> None:
    with pytest.raises(CorpusError):
        load_corpus(_mutated(change))


def test_a_file_that_is_not_json_is_refused() -> None:
    with pytest.raises(CorpusError, match="malformed"):
        load_corpus(b"\xff not json")
