"""Measure UC-10 end to end on the evaluation questions, against the real stack and model.

Every question in ``tests/fixtures/retrieval/questions.json`` - nineteen in
scope and two out of scope, each in English, Urdu and Roman Urdu - plus the
demo's unsupported question is asked through the production path: sealed,
masked by GLiNER, translated, retrieved from Qdrant and Neo4j, drafted and
verified by the configured Gemini model, and stored. It reports, per language:

* supported - share of in-scope questions answered with a SUPPORTED verdict;
* precision and recall of the cited provisions against the expected ones;
* agreement - share of in-scope questions whose three languages cite the
  same set with the same verdict (the brief's definition of equivalent);
* out of scope / unsupported - share given no generated answer, as required;
* latency - median and 90th percentile from asking to the stored outcome
  (UC-10's target: 90% within 20 seconds).

Writes ``docs/evaluation/m5-reasoning.json`` and prints a Markdown summary.
Needs the compose stores running with the knowledge base published, the
cached models, and ``FINBOT_GEMINI_API_KEY`` in the environment. It spends
about 240 model calls of the free tier's daily quota.

Usage (from backend/, with the root .env exported):
    uv run python -m scripts.evaluate_reasoning [--intents N] [--output PATH]

``--intents N`` asks only the first N in-scope intents (and no out-of-scope
ones), to re-measure within what is left of a day's quota.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from finbot.application.tax_question_service import TaxQuestionService
from finbot.config import LlmProvider, Settings, load_settings
from finbot.domain.enums import QueryOutcome, SupportStatus, UserRole
from finbot.domain.models.user import User
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.jobs.worker import build_runners

BACKEND = Path(__file__).resolve().parents[1]
QUESTIONS = BACKEND / "tests" / "fixtures" / "retrieval" / "questions.json"
DEMO = BACKEND / "tests" / "fixtures" / "demo" / "questions.json"
OUTPUT = BACKEND.parent / "docs" / "evaluation" / "m5-reasoning.json"
LANGUAGES = ("EN", "UR", "ROMAN_UR")
LATENCY_TARGET_SECONDS = 20.0
NO_ANSWER = {QueryOutcome.OUT_OF_SCOPE, QueryOutcome.ESCALATED_UNSUPPORTED}


class _NoQueue:
    """The evaluation runs each question itself, in order."""

    async def enqueue_tax_question(self, job_id: UUID) -> None:
        return None


def _cases(intents: int | None) -> list[dict[str, Any]]:
    fixture = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if intents is not None:
        fixture = {"intents": fixture["intents"][:intents], "out_of_scope": []}
    cases = [
        {
            "id": item["id"],
            "kind": "in_scope",
            "tax_year": item["tax_year"],
            "expected": item["expected"],
            "language": language,
            "question": text,
        }
        for item in fixture["intents"]
        for language, text in item["variants"].items()
    ]
    cases += [
        {
            "id": item["id"],
            "kind": "out_of_scope",
            "tax_year": item["tax_year"],
            "expected": [],
            "language": language,
            "question": text,
        }
        for item in fixture["out_of_scope"]
        for language, text in item["variants"].items()
    ]
    if intents is not None:
        return cases
    demo = json.loads(DEMO.read_text(encoding="utf-8"))["unsupported"]
    cases.append(
        {
            "id": "demo_unsupported",
            "kind": "unsupported",
            "tax_year": demo["tax_year"],
            "expected": [],
            "language": "EN",
            "question": demo["variants"]["EN"],
        }
    )
    return cases


async def _run(intents: int | None) -> dict[str, Any]:
    results = await answer_questions(_cases(intents))
    return {
        "model": replace_settings().gemini_models,
        "questions": results,
        "summary": _summary(results),
    }


async def answer_questions(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ask each case through the production path, in order; what was stored for each."""
    settings = replace_settings()
    engine = build_engine(settings.database_url.get_secret_value())
    session_factory = build_session_factory(engine)

    def unit_of_work() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session_factory)

    runners, closers, _ = build_runners(settings)
    questions = TaxQuestionService(
        unit_of_work=unit_of_work,
        cipher=AesGcmEnvelopeCipher(settings.document_master_key_bytes),
        job_queue=_NoQueue(),  # type: ignore[arg-type]
        clock=SystemClock(),
    )
    now = datetime.now(UTC)
    user = User(
        uuid4(), "Evaluation", f"eval.{uuid4().hex}@example.test", "-", UserRole.CITIZEN, now
    )
    async with unit_of_work() as unit:
        await unit.users.add(user)
        await unit.commit()

    results = []
    try:
        for number, case in enumerate(cases, start=1):
            started = time.monotonic()
            asked = await questions.ask(user.user_id, case["question"], tax_year=case["tax_year"])
            async with unit_of_work() as unit:
                job = next(
                    j
                    for j in await unit.jobs.list_unfinished_for_user(user.user_id)
                    if j.subject_id == asked.query_id
                )
            await runners.questions.run(job.job_id)
            seconds = time.monotonic() - started
            async with unit_of_work() as unit:
                query = await unit.tax.get_query(asked.query_id)
                if query is None:
                    raise LookupError(asked.query_id)
                records = await unit.knowledge_base.get_evidence(query.citations)
            answered = query.support_status is SupportStatus.SUPPORTED
            cited = sorted(r.provision_version_id for r in records) if answered else []
            results.append(
                {
                    **case,
                    "outcome": None if query.outcome is None else query.outcome.value,
                    "support_status": None
                    if query.support_status is None
                    else query.support_status.value,
                    "confidence": query.confidence,
                    "cited": cited,
                    "question_english": query.question_english,
                    "question_masked": query.question_text,
                    "answer": query.answer_text,
                    "case_summary": query.escalation_payload,
                    "wants_calculation_routed": query.wants_calculation,
                    "seconds": round(seconds, 1),
                    "failure_reason": query.failure_reason,
                }
            )
            sys.stdout.write(
                f"{number:>3} {case['language']:<8} {case['id']:<34} "
                f"{results[-1]['outcome']} {seconds:5.1f}s\n"
            )
            sys.stdout.flush()
    finally:
        # An interrupted run must not leave queued jobs behind: the worker's sweep would
        # pick them up later and spend model credit on an evaluation nobody is reading.
        async with unit_of_work() as unit:
            for job in await unit.jobs.list_unfinished_for_user(user.user_id):
                await unit.jobs.save(job.failed(datetime.now(UTC), "evaluation ended"))
            await unit.commit()
        for close in closers:
            await close()
        await engine.dispose()
    return results


def replace_settings() -> Settings:
    """The configured settings, with a live model: replayed recordings are not measured."""
    settings = load_settings()
    if settings.llm_provider is LlmProvider.RECORDED:
        return settings.model_copy(update={"llm_provider": LlmProvider.GEMINI})
    return settings


def _ratio(hits: int, total: int) -> float | None:
    return round(hits / total, 3) if total else None


def _summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    in_scope = [r for r in results if r["kind"] == "in_scope"]
    for language in LANGUAGES:
        mine = [r for r in in_scope if r["language"] == language]
        supported = [r for r in mine if r["support_status"] == SupportStatus.SUPPORTED.value]
        cited = sum(len(r["cited"]) for r in supported)
        relevant = sum(len(set(r["cited"]) & set(r["expected"])) for r in supported)
        expected = sum(len(r["expected"]) for r in supported)
        summary[language] = {
            "questions": len(mine),
            "supported": _ratio(len(supported), len(mine)),
            "citation_precision": _ratio(relevant, cited),
            "citation_recall": _ratio(relevant, expected),
        }
    by_intent: dict[str, dict[str, tuple[str | None, tuple[str, ...]]]] = {}
    for r in in_scope:
        by_intent.setdefault(r["id"], {})[r["language"]] = (r["support_status"], tuple(r["cited"]))
    agreeing = [i for i, langs in by_intent.items() if len(set(langs.values())) == 1]
    refused = [r for r in results if r["kind"] != "in_scope"]
    seconds = sorted(r["seconds"] for r in results)
    summary["agreement"] = _ratio(len(agreeing), len(by_intent))
    summary["agreeing_intents"] = sorted(agreeing)
    summary["no_answer_when_unanswerable"] = _ratio(
        sum(r["outcome"] in {o.value for o in NO_ANSWER} for r in refused), len(refused)
    )
    summary["median_seconds"] = statistics.median(seconds)
    summary["p90_seconds"] = seconds[max(0, int(len(seconds) * 0.9) - 1)]
    summary["within_target"] = _ratio(
        sum(s <= LATENCY_TARGET_SECONDS for s in seconds), len(seconds)
    )
    return summary


def main() -> None:
    """Ask every question, write the report, print the summary."""
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    arguments.add_argument("--intents", type=int, default=None)
    arguments.add_argument("--output", type=Path, default=OUTPUT)
    options = arguments.parse_args()
    report = asyncio.run(_run(options.intents))
    options.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    s = report["summary"]
    lines = ["| Language | Supported | Citation precision | Citation recall |", "|---|---|---|---|"]
    lines += [
        f"| {lang} | {s[lang]['supported']} | {s[lang]['citation_precision']} |"
        f" {s[lang]['citation_recall']} |"
        for lang in LANGUAGES
    ]
    lines += [
        "",
        f"Agreement across languages: {s['agreement']}",
        f"No answer when unanswerable: {s['no_answer_when_unanswerable']}",
        f"Latency: median {s['median_seconds']} s, p90 {s['p90_seconds']} s,"
        f" within 20 s {s['within_target']}",
    ]
    sys.stdout.write("\n".join(lines) + f"\n\nwrote {options.output}\n")


if __name__ == "__main__":
    main()
