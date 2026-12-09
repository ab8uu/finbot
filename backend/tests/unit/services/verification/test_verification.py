"""Chain-of-Verification: fixed checks, factored answers, the cross-check and the verdict."""

from __future__ import annotations

import pytest

from finbot.domain.enums import SupportStatus
from finbot.domain.models.explanation import Claim, Draft
from finbot.services.verification.claim_checker import (
    CLAIM_WITHOUT_EVIDENCE,
    FIGURE_NOT_IN_EVIDENCE,
    MISSING_VERIFICATION_QUESTION,
    NO_CLAIMS,
    QUESTION_NOT_ANSWERED,
    UNKNOWN_EVIDENCE,
    check_draft,
)
from finbot.services.verification.figures import figures, figures_in_words, known_figures
from finbot.services.verification.verification_service import (
    LOW_CONFIDENCE,
    NOT_VERIFIED,
    VERIFIER_UNAVAILABLE,
    VerificationService,
)
from tests.fakes.llm import ScriptedLlm, answers_reply, verdicts_reply
from tests.unit.services.verification.evidence import SALARY

WHO = Claim(
    "Every person responsible for paying salary must deduct tax at the time of payment.",
    ("E1",),
    "Who must deduct tax from salary, and when?",
)
HEAD = Claim(
    "Salary is chargeable under the head Salary.", ("E2",), "Under which head is salary taxed?"
)


def _draft(*claims: Claim, answer: str = "An answer.") -> Draft:
    return Draft(answer=answer, claims=claims, model="scripted")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Rs. 4,100,000/- and 35%", {"4100000", "35"}),
        ("۳۶ سال", {"36"}),
        ("2.50 and 2.5", {"2.5"}),
        ("no figures", set()),
        ("3.6 million, 36 lakh, 1.5 crore and 12.5m", {"3600000", "15000000", "12500000"}),
        ("۳۶ لاکھ تنخواہ", {"3600000"}),
        ("250k a month", {"250000"}),
        ("salry of 3 milion", {"3000000"}),
        ("tax year 2026 mein 5 months", {"2026", "5"}),
    ],
)
def test_figures_written_in_digits_are_normalised(text: str, expected: set[str]) -> None:
    assert figures(text) == expected


def test_figures_written_in_words_count_too() -> None:
    found = figures_in_words(
        "exceeds seventy-five per cent; rupees ten million; five hundred thousand"
    )

    assert {"75", "10", "10000000", "500000"} <= found


def test_known_figures_combine_digits_and_words() -> None:
    assert {"2001", "75"} <= known_figures("Income Tax Ordinance, 2001", "seventy-five per cent")


@pytest.mark.parametrize(
    ("draft", "failure"),
    [
        (_draft(), NO_CLAIMS),
        (
            Draft("Only a related point.", (WHO,), "scripted", answers_question=False),
            QUESTION_NOT_ANSWERED,
        ),
        (_draft(Claim("A claim.", (), "Q?")), CLAIM_WITHOUT_EVIDENCE),
        (_draft(Claim("A claim.", ("E9",), "Q?")), UNKNOWN_EVIDENCE),
        (_draft(Claim("A claim.", ("E1",), "")), MISSING_VERIFICATION_QUESTION),
        (_draft(WHO, answer="Your tax is Rs. 466,000."), FIGURE_NOT_IN_EVIDENCE),
    ],
    ids=["no-claims", "not-answered", "no-evidence", "unknown-ref", "no-question", "stray-figure"],
)
def test_a_draft_failing_a_fixed_check_is_caught(draft: Draft, failure: str) -> None:
    failures, _ = check_draft(draft, SALARY)

    assert failure in failures


def test_figures_from_the_evidence_or_the_rules_working_are_allowed() -> None:
    draft = _draft(
        Claim(
            "Above Rs. 3,200,000 the rate is 30% plus Rs. 346,000; your tax is Rs. 466,000.",
            ("E3",),
            "Q?",
        )
    )

    assert check_draft(draft, SALARY) == ([FIGURE_NOT_IN_EVIDENCE], ["466000"])
    assert check_draft(draft, SALARY, allowed_texts=["Income tax for the year: 466000.00"]) == (
        [],
        [],
    )


async def test_a_draft_whose_claims_all_check_out_is_supported_and_cites_what_it_rests_on() -> None:
    llm = ScriptedLlm()
    llm.queue(
        "answers", answers_reply("The employer, at the time of payment.", "Under the head Salary.")
    )
    llm.queue("verdicts", verdicts_reply(True, True))

    outcome = await VerificationService(llm).verify(_draft(HEAD, WHO), SALARY)

    assert outcome.support_status is SupportStatus.SUPPORTED
    assert (outcome.confidence, outcome.failures) == (1.0, ())
    assert outcome.cited_refs == ("E1", "E2")


async def test_the_verifier_answers_without_seeing_the_draft() -> None:
    llm = ScriptedLlm()
    llm.queue("answers", answers_reply("a"))
    llm.queue("verdicts", verdicts_reply(True))

    await VerificationService(llm).verify(_draft(WHO, answer="SECRET DRAFT TEXT"), SALARY)

    answering = llm.prompts[0]
    assert WHO.verification_question in answering
    assert "SECRET DRAFT TEXT" not in answering
    assert WHO.text not in answering


async def test_one_unverified_claim_escalates_the_whole_draft() -> None:
    llm = ScriptedLlm()
    llm.queue("answers", answers_reply("a", "The evidence does not say."))
    llm.queue("verdicts", verdicts_reply(True, False))

    outcome = await VerificationService(llm).verify(_draft(WHO, HEAD), SALARY)

    assert outcome.support_status is SupportStatus.ESCALATED
    assert outcome.failures == (NOT_VERIFIED, LOW_CONFIDENCE)
    assert (outcome.confidence, outcome.cited_refs) == (0.5, ())


async def test_a_question_may_get_only_its_confirmed_claims() -> None:
    llm = ScriptedLlm()
    llm.queue("answers", answers_reply("a", "The evidence does not say."))
    llm.queue("verdicts", verdicts_reply(True, False))

    outcome = await VerificationService(llm).verify(
        _draft(WHO, HEAD, answer="Unconfirmed prose."), SALARY, allow_partial=True
    )

    assert outcome.support_status is SupportStatus.SUPPORTED
    assert outcome.partial_answer == f"- {WHO.text}"
    assert (outcome.confidence, outcome.cited_refs) == (0.5, ("E1",))


async def test_no_confirmed_claim_still_escalates_when_partial_is_allowed() -> None:
    llm = ScriptedLlm()
    llm.queue("answers", answers_reply("a", "b"))
    llm.queue("verdicts", verdicts_reply(False, False))

    outcome = await VerificationService(llm).verify(_draft(WHO, HEAD), SALARY, allow_partial=True)

    assert outcome.support_status is SupportStatus.ESCALATED
    assert outcome.partial_answer is None


async def test_a_missing_verdict_counts_as_not_verified() -> None:
    llm = ScriptedLlm()
    llm.queue("answers", answers_reply("a", "b"))
    llm.queue("verdicts", {"verdicts": [{"index": 0, "consistent": True, "reason": "r"}]})

    outcome = await VerificationService(llm).verify(_draft(WHO, HEAD), SALARY)

    assert outcome.support_status is SupportStatus.ESCALATED
    assert outcome.checks[1].reason == "no verdict"


async def test_degraded_retrieval_lowers_confidence_but_a_verified_draft_still_passes() -> None:
    llm = ScriptedLlm()
    llm.queue("answers", answers_reply("a"))
    llm.queue("verdicts", verdicts_reply(True))

    outcome = await VerificationService(llm).verify(_draft(WHO), SALARY, degraded=True)

    assert (outcome.support_status, outcome.confidence) == (SupportStatus.SUPPORTED, 0.85)


async def test_a_draft_failing_fixed_checks_costs_no_model_call() -> None:
    llm = ScriptedLlm()

    outcome = await VerificationService(llm).verify(_draft(), SALARY)

    assert outcome.failures == (NO_CLAIMS,)
    assert llm.prompts == []


async def test_a_verifier_that_cannot_be_reached_escalates_never_passes() -> None:
    llm = ScriptedLlm()
    llm.unavailable = True

    outcome = await VerificationService(llm).verify(_draft(WHO), SALARY)

    assert (outcome.support_status, outcome.failures) == (
        SupportStatus.ESCALATED,
        (VERIFIER_UNAVAILABLE,),
    )


async def test_a_calculation_is_verified_against_the_rules_working_too() -> None:
    llm = ScriptedLlm()
    llm.queue("answers", answers_reply("466000.00"))
    llm.queue("verdicts", verdicts_reply(True))
    claim = Claim("Your income tax is Rs. 466,000.", ("E3",), "What is the income tax?")

    outcome = await VerificationService(llm).verify(
        _draft(claim), SALARY, working=["Income tax for the year: 466000.00"]
    )

    assert outcome.supported
    assert "Calculation by FinBot's tested rule" in llm.prompts[0]


async def test_a_figure_the_user_gave_may_be_repeated_but_is_still_verified() -> None:
    claim = Claim(
        "A salary of Rs. 3.6 million falls in the slab above Rs. 3,200,000.", ("E3",), "Q?"
    )
    llm = ScriptedLlm()
    llm.queue("answers", answers_reply("Above Rs. 3,200,000: Rs. 346,000 plus 30%."))
    llm.queue("verdicts", verdicts_reply(True))

    refused = await VerificationService(ScriptedLlm()).verify(_draft(claim), SALARY)
    outcome = await VerificationService(llm).verify(
        _draft(claim), SALARY, stated_by_user=["meri salary 36 lakh hai"]
    )

    assert refused.failures == (FIGURE_NOT_IN_EVIDENCE,)
    assert outcome.supported
    assert claim.text in llm.prompts[1]
