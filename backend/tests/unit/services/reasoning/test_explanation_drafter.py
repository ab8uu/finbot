from __future__ import annotations

from datetime import date

import pytest

from finbot.domain.enums import QueryLanguage
from finbot.interfaces.llm_service import LlmUnavailableError
from finbot.services.reasoning.explanation_drafter import (
    Exchange,
    ExplanationDrafter,
    WorkingLine,
)
from tests.fakes.llm import ScriptedLlm, draft_reply
from tests.unit.services.verification.evidence import SALARY


async def _answer(llm: ScriptedLlm, **changes: object) -> object:
    arguments: dict[str, object] = {
        "language": QueryLanguage.UR,
        "tax_year": 2026,
        "effective_date": date(2026, 6, 30),
        "evidence": SALARY,
    }
    arguments.update(changes)
    return await ExplanationDrafter(llm).draft_answer("Who deducts [NAME]'s tax?", **arguments)  # type: ignore[arg-type]


async def test_a_draft_is_read_into_claims_with_their_evidence_and_questions() -> None:
    llm = ScriptedLlm({"answer": [draft_reply("Jawab", ("Daawa", ["E1"], "Who deducts?"))]})

    draft = await _answer(llm)

    assert draft.answer == "Jawab"  # type: ignore[attr-defined]
    ((claim),) = draft.claims  # type: ignore[attr-defined]
    assert (claim.text, claim.evidence_refs, claim.verification_question) == (
        "Daawa",
        ("E1",),
        "Who deducts?",
    )


async def test_the_prompt_carries_the_rules_language_date_evidence_and_masked_question() -> None:
    llm = ScriptedLlm({"answer": [draft_reply("a")]})

    await _answer(llm)

    prompt = llm.prompts[0]
    assert "ONLY the evidence" in prompt
    assert "Do not calculate" in prompt
    assert "Urdu, written in Urdu script" in prompt
    assert "law in force on 2026-06-30" in prompt
    assert "[E1] Income Tax Ordinance, 2001, Section 149(1)" in prompt
    assert "<question>Who deducts [NAME]'s tax?</question>" in prompt
    assert "never" in prompt


async def test_earlier_turns_are_given_for_context_only() -> None:
    llm = ScriptedLlm({"answer": [draft_reply("a")]})
    history = [Exchange(f"q{i}", f"a{i}") for i in range(5)]

    await _answer(llm, history=history)

    prompt = llm.prompts[0]
    assert "for context only" in prompt
    assert "Q: q4" in prompt
    assert "Q: q1" not in prompt


async def test_a_calculation_explanation_shows_the_rules_working() -> None:
    llm = ScriptedLlm({"answer": [draft_reply("a")]})

    await ExplanationDrafter(llm).draft_calculation(
        rule_name="salary_tax ty2026_v1",
        tax_year=2026,
        working=[WorkingLine("Income tax for the year", "466,000.00")],
        evidence=SALARY,
    )

    assert "- Income tax for the year: Rs. 466,000.00" in llm.prompts[0]
    assert "Do not calculate anything new" in llm.prompts[0]


async def test_a_draft_that_ignores_the_schema_is_treated_as_no_model() -> None:
    llm = ScriptedLlm({"answer": [{"answer": "a", "claims": [{"evidence_ids": []}]}]})

    with pytest.raises(LlmUnavailableError):
        await _answer(llm)


async def test_evidence_ids_written_into_the_prose_are_removed() -> None:
    llm = ScriptedLlm(
        {"answer": [draft_reply("Salary is taxed [E1]. Your employer deducts it (E2, E5).")]}
    )

    draft = await _answer(llm)

    assert draft.answer == "Salary is taxed. Your employer deducts it."  # type: ignore[attr-defined]


async def test_a_draft_saying_the_question_is_not_answered_is_read_as_such() -> None:
    reply = {**draft_reply("Only a related point.", ("x", ["E1"], "q?")), "answers_question": False}
    llm = ScriptedLlm({"answer": [reply]})

    draft = await _answer(llm)

    assert draft.answers_question is False  # type: ignore[attr-defined]


async def test_questions_for_missing_facts_are_kept_at_most_three() -> None:
    asked = ["Which tax year?", " ", "Is it salary or business income?", "Filer?", "Amount?"]
    reply = {**draft_reply("Part answer.", ("x", ["E1"], "q?")), "follow_up_questions": asked}
    llm = ScriptedLlm({"answer": [reply]})

    draft = await _answer(llm)

    assert draft.follow_up_questions == (  # type: ignore[attr-defined]
        "Which tax year?",
        "Is it salary or business income?",
        "Filer?",
    )


async def test_a_draft_without_questions_asks_none() -> None:
    llm = ScriptedLlm({"answer": [draft_reply("Jawab", ("Daawa", ["E1"], "Who deducts?"))]})

    draft = await _answer(llm)

    assert draft.follow_up_questions == ()  # type: ignore[attr-defined]


async def test_the_prompt_asks_for_follow_up_questions_only_when_facts_are_missing() -> None:
    llm = ScriptedLlm({"answer": [draft_reply("Jawab", ("Daawa", ["E1"], "Who deducts?"))]})

    await _answer(llm)

    assert "follow_up_questions" in llm.prompts[0]
