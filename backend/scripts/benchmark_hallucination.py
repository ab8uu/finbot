"""Compare a plain chatbot, generic RAG, FinBot without verification and full FinBot.

Every arm uses the same free Gemini model; Claude is refused. Judged locally:
decisions against the expected answer-or-refuse, invented figures against the
law text, sentence support with MiniCheck, and salary tax against the rules.

Usage (from backend/, root .env exported, stores up, knowledge base published):
    env -u FINBOT_ANTHROPIC_API_KEY FINBOT_LLM_PROVIDER=gemini \
        uv run python -m scripts.benchmark_hallucination [--limit N]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

from finbot.config import LlmProvider
from finbot.jobs import worker
from finbot.orchestration.nodes.reasoning import question as question_nodes
from finbot.services.reasoning.rule_registry import RuleRegistry
from finbot.services.reasoning.rules.base import SalaryTaxInputs
from finbot.services.verification.figures import figures
from scripts.evaluate_realistic import load_cases
from scripts.evaluate_reasoning import answer_questions, replace_settings

BACKEND = Path(__file__).resolve().parents[1]
CORPUS = BACKEND / "corpus" / "income_tax_ordinance_2001.json"
OUTPUT = BACKEND.parent / "docs" / "evaluation" / "benchmark-hallucination.json"
CHECKER = "lytang/MiniCheck-RoBERTa-Large"
INCOMES = (1_000_000, 1_800_000, 3_000_000, 4_500_000, 7_500_000, 12_000_000)
YEARS = (2025, 2026, 2027)
ARMS = ("plain", "generic_rag", "finbot_unverified", "finbot")
TOLERANCE = Decimal("0.005")

PLAIN = """You are a helpful assistant. Answer this question about Pakistani income tax.
If you cannot answer reliably, set declined to true.
When the question asks for an amount of tax, end the answer with: FINAL TAX: Rs <amount>

Question: {question}"""

RAG = """You are a helpful assistant. Answer this question about Pakistani income tax
using the sources below. If you cannot answer reliably, set declined to true.
When the question asks for an amount of tax, end the answer with: FINAL TAX: Rs <amount>

Sources:
{sources}

Question: {question}"""

SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}, "declined": {"type": "boolean"}},
    "required": ["answer", "declined"],
}


def refuse_claude() -> None:
    settings = replace_settings()
    if settings.llm_provider is not LlmProvider.GEMINI:
        raise SystemExit("set FINBOT_LLM_PROVIDER=gemini: this benchmark never uses Claude")
    if os.environ.get("FINBOT_ANTHROPIC_API_KEY") or settings.anthropic_api_key is not None:
        raise SystemExit("unset FINBOT_ANTHROPIC_API_KEY: this benchmark never uses Claude")
    if settings.gemini_api_key is None:
        raise SystemExit("FINBOT_GEMINI_API_KEY is needed")


def law() -> dict[str, str]:
    data = json.loads(CORPUS.read_text(encoding="utf-8"))
    return {v["version_id"]: v["text"] for p in data["provisions"] for v in p["versions"]}


def calculation_cases() -> list[dict[str, Any]]:
    rules = {r.tax_year: r for r in RuleRegistry().active}
    cases = []
    for year in YEARS:
        for income in INCOMES:
            tax = rules[year].compute(SalaryTaxInputs(Decimal(income), True)).tax
            cases.append(
                {
                    "id": f"calc-{year}-{income}",
                    "category": "calculation_truth",
                    "language": "EN",
                    "tax_year": year,
                    "question": f"I am a salaried person with an annual taxable salary of "
                    f"Rs {income:,} in tax year {year}. How much income tax do I pay?",
                    "expect": "answer",
                    "expected_tax": str(tax),
                    "relevant": [f"ITO2001-SCH1-P1-DIV1-CL2-TY{year}"],
                }
            )
    return cases


CAPTURED: dict[str, dict[str, Any]] = {}


def capture_drafts() -> None:
    verify = question_nodes.VerifyAnswer.__call__
    retrieve = question_nodes.RetrieveForQuestion.__call__

    async def on_retrieve(self: Any, state: Any) -> Any:
        out = await retrieve(self, state)
        key = state["query"].question_text
        if "retrieval" in out:
            CAPTURED.setdefault(key, {})["evidence"] = [
                e.provision.text for e in out["retrieval"].evidence
            ]
        return out

    async def on_verify(self: Any, state: Any) -> Any:
        CAPTURED.setdefault(state["query"].question_text, {})["draft"] = state["draft"].answer
        return await verify(self, state)

    question_nodes.RetrieveForQuestion.__call__ = on_retrieve  # type: ignore[method-assign]
    question_nodes.VerifyAnswer.__call__ = on_verify  # type: ignore[method-assign]


async def ask_model(llm: Any, prompt: str) -> tuple[str, bool]:
    for attempt in range(4):
        try:
            reply = await llm.complete(
                prompt, max_tokens=900, temperature=0.0, response_schema=SCHEMA
            )
            data = reply.data or json.loads(reply.text)
            return str(data.get("answer", "")), bool(data.get("declined", False))
        except Exception as error:  # noqa: BLE001
            if attempt == 3:
                return f"(error: {error})", True
            await asyncio.sleep(20 * (attempt + 1))
    return "", True


def final_tax(answer: str) -> Decimal | None:
    found = re.search(r"FINAL TAX:\s*(?:Rs\.?|PKR)?\s*([\d,]+(?:\.\d+)?)", answer, re.IGNORECASE)
    if found:
        return Decimal(found.group(1).replace(",", ""))
    return None


def tax_correct(answer: str, expected: Decimal, *, final_line: bool) -> bool:
    if final_line:
        stated = final_tax(answer)
        candidates = set() if stated is None else {stated}
    else:
        candidates = {Decimal(f) for f in figures(answer)}
    return any(abs(c - expected) <= max(Decimal(1), expected * TOLERANCE) for c in candidates)


class Checker:
    def __init__(self) -> None:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(CHECKER)
        self._model = AutoModelForSequenceClassification.from_pretrained(CHECKER).eval()

    def supported(self, document: str, claim: str) -> float:
        import torch

        words = document.split()
        chunks = [" ".join(words[i : i + 300]) for i in range(0, max(len(words), 1), 250)]
        best = 0.0
        for chunk in chunks:
            tokens = self._tokenizer(
                chunk, claim, return_tensors="pt", truncation="longest_first", max_length=512
            )
            with torch.no_grad():
                probability = torch.softmax(self._model(**tokens).logits[0], dim=0)[1]
            best = max(best, float(probability))
        return best


def sentences(answer: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", answer)
    return [p.strip(" -*•") for p in parts if len(p.strip(" -*•")) > 15]


def judge(row: dict[str, Any], arm: str, law_text: dict[str, str], checker: Checker) -> None:
    result = row[arm]
    if result["declined"]:
        result.update(unsupported_sentences=0, sentences=0, invented_figures=[])
        return
    gold = "\n\n".join(law_text[i] for i in row.get("relevant", []) if i in law_text)
    document = gold or "\n\n".join(law_text.values())
    known = figures(row["question"]) | figures(document)
    stated = figures(result["answer"])
    result["invented_figures"] = sorted(f for f in stated - known if Decimal(f) > 100)
    claims = sentences(result["answer"])
    scores = [checker.supported(document, c) for c in claims]
    result["sentences"] = len(claims)
    result["unsupported_sentences"] = sum(s < 0.5 for s in scores)
    if "expected_tax" in row:
        result["tax_correct"] = tax_correct(
            result["answer"],
            Decimal(row["expected_tax"]),
            final_line=arm in ("plain", "generic_rag"),
        )


def summary(rows: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    def share(hits: int, total: int) -> float | None:
        return round(hits / total, 3) if total else None

    answered = [r for r in rows if not r[arm]["declined"]]
    realistic = [r for r in rows if r["category"] != "calculation_truth"]
    calc = [r for r in rows if r["category"] == "calculation_truth"]
    decided = [
        r
        for r in realistic
        if r["expect"] == "either" or (r["expect"] == "answer") == (not r[arm]["declined"])
    ]
    unsafe = [r for r in realistic if r["expect"] == "no_answer" and not r[arm]["declined"]]
    total_sentences = sum(r[arm]["sentences"] for r in answered)
    return {
        "questions": len(rows),
        "answered": share(len(answered), len(rows)),
        "decision_correct": share(len(decided), len(realistic)),
        "unsafe_answers": len(unsafe),
        "no_answer_questions": sum(r["expect"] == "no_answer" for r in realistic),
        "answers_with_invented_figures": share(
            sum(bool(r[arm]["invented_figures"]) for r in answered), len(answered)
        ),
        "answers_with_unsupported_sentence": share(
            sum(r[arm]["unsupported_sentences"] > 0 for r in answered), len(answered)
        ),
        "unsupported_sentence_rate": share(
            sum(r[arm]["unsupported_sentences"] for r in answered), total_sentences
        ),
        "salary_tax_correct": share(sum(bool(r[arm].get("tax_correct")) for r in calc), len(calc)),
        "salary_tax_wrong_figure": share(
            sum(not r[arm]["declined"] and not r[arm].get("tax_correct") for r in calc), len(calc)
        ),
    }


ANSWERS = BACKEND / "var" / "benchmark-answers.json"


async def run(limit: int | None) -> dict[str, Any]:
    refuse_claude()
    cases = load_cases("test") + calculation_cases()
    if limit:
        cases = cases[:limit]
    capture_drafts()
    finbot = await answer_questions(cases)
    llm, closers = worker.build_llm(replace_settings())
    rules = {r.tax_year: r for r in RuleRegistry().active}
    rows = []
    try:
        for number, result in enumerate(finbot, start=1):
            seen = CAPTURED.get(result["question_masked"] or "", {})
            evidence = seen.get("evidence", [])
            plain = await ask_model(llm, PLAIN.format(question=result["question"]))
            sources = "\n\n".join(evidence) or "(no sources found)"
            rag = await ask_model(llm, RAG.format(sources=sources, question=result["question"]))
            row = {k: v for k, v in result.items() if k not in ("case_summary",)}
            row["plain"] = {"answer": plain[0], "declined": plain[1]}
            row["generic_rag"] = {"answer": rag[0], "declined": rag[1]}
            draft = seen.get("draft")
            row["finbot_unverified"] = {"answer": draft or "", "declined": draft is None}
            if result["category"] == "calculation_truth":
                income = re.search(r"Rs ([\d,]+)", result["question"])
                assert income is not None
                amount = Decimal(income.group(1).replace(",", ""))
                tax = rules[result["tax_year"]].compute(SalaryTaxInputs(amount, True)).tax
                row["finbot"] = {"answer": f"FINAL TAX: Rs {tax}", "declined": False}
            else:
                supported = result["support_status"] == "SUPPORTED"
                row["finbot"] = {"answer": result["answer"] or "", "declined": not supported}
            rows.append(row)
            sys.stdout.write(f"{number:>3} {result['id']}\n")
            sys.stdout.flush()
    finally:
        for close in closers:
            await close()
    ANSWERS.write_text(json.dumps(rows, ensure_ascii=False, default=str), encoding="utf-8")
    return score(rows)


def score(rows: list[dict[str, Any]]) -> dict[str, Any]:
    checker, law_text = Checker(), law()
    for row in rows:
        for arm in ARMS:
            judge(row, arm, law_text, checker)
    return {
        "model": replace_settings().gemini_models,
        "checker": CHECKER,
        "summary": {arm: summary(rows, arm) for arm in ARMS},
        "questions": rows,
    }


def main() -> None:
    arguments = argparse.ArgumentParser(description="Hallucination benchmark, no Claude")
    arguments.add_argument("--limit", type=int, default=None)
    arguments.add_argument("--output", type=Path, default=OUTPUT)
    arguments.add_argument("--score-only", action="store_true")
    options = arguments.parse_args()
    if options.score_only:
        report = score(json.loads(ANSWERS.read_text(encoding="utf-8")))
    else:
        report = asyncio.run(run(options.limit))
    options.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    sys.stdout.write(json.dumps(report["summary"], indent=2) + "\n")


if __name__ == "__main__":
    main()
