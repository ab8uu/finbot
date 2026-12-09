"""Brief section 9: there is NO code path that returns an unverified explanation to the user.

Generated text reaches a user only through ``answer`` on a question or
``explanation`` on a calculation. Each layer refuses it without a SUPPORTED
verdict on its own, so a bug in one cannot leak a draft:

1. the graphs - every verdict the verifier can give, and every way it can
   fail, is run, and text survives only a SUPPORTED one;
2. the domain - a result carrying text without that verdict cannot be built;
3. the response - a stored row is shown with its text only if it is verified
   (the database CHECKs ``only_verified_answers`` and
   ``only_verified_explanations`` are proven in the integration suite).
"""

from __future__ import annotations

import itertools
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from finbot.api.schemas.tax import CalculationResponse, QuestionResponse
from finbot.application.tax_calculation_service import CalculationView
from finbot.application.tax_question_service import QueryView
from finbot.domain.enums import (
    CalculationOutcome,
    QueryLanguage,
    QueryOutcome,
    RunStatus,
    SupportStatus,
)
from finbot.domain.models.tax import CalculationResult, QueryResult, TaxCalculation, TaxQuery
from finbot.domain.models.user import User
from tests.fakes.harness import build_harness
from tests.fakes.llm import answers_reply, draft_reply, verdicts_reply
from tests.fakes.reasoning import ReasoningHarness
from tests.unit.services.retrieval.knowledge_base import loaded_stores

NOW = datetime(2026, 10, 20, 9, 0, tzinfo=UTC)
DRAFT = "THIS DRAFT MUST NEVER BE SHOWN UNVERIFIED"
WHO = "Who deducts the tax on my salary?"
CLAIM = ("Employers deduct it.", ["E1"], "Who deducts?")
# Every way verification can go: (verdicts or None for "no reply", model reachable).
SCENARIOS = [
    ((True,), True),
    ((False,), True),
    ((True, False), True),
    (None, True),
    ((True,), False),
]


async def _flows(verdicts: tuple[bool, ...] | None, reachable: bool) -> tuple[str | None, ...]:
    m5 = ReasoningHarness(build_harness(), await loaded_stores())
    user: User = await m5.harness.register_verified()
    m5.stores.ask(WHO, {"ITO2001-S149-1-SALARY-WITHHOLDING": 0.6})
    claims = [CLAIM] * (len(verdicts) if verdicts else 1)
    for _ in range(2):
        m5.llm.queue("answer", draft_reply(DRAFT, *claims))
        m5.llm.queue("answers", answers_reply(*(["a"] * len(claims))))
        if verdicts is not None:
            m5.llm.queue("verdicts", verdicts_reply(*verdicts))
    m5.llm.unavailable = not reachable
    query = await m5.ask(user, WHO)
    calculation = await m5.calculate(user, 2026, "3600000")
    return query.answer_text, calculation.explanation_text


@pytest.mark.parametrize(("verdicts", "reachable"), SCENARIOS)
async def test_text_survives_the_graphs_only_as_verified_claims(
    verdicts: tuple[bool, ...] | None, reachable: bool
) -> None:
    shown = await _flows(verdicts, reachable)

    fully_verified = reachable and verdicts is not None and all(verdicts)
    partly_verified = reachable and verdicts is not None and any(verdicts)
    if fully_verified:
        assert shown == (DRAFT, DRAFT)
    elif partly_verified:
        # A question shows only its confirmed claims, never the draft; a calculation nothing.
        assert shown == (f"- {CLAIM[0]}", None)
    else:
        assert shown == (None, None)


@pytest.mark.parametrize("status", [None, SupportStatus.ESCALATED])
def test_the_domain_refuses_an_answer_without_a_supported_verdict(
    status: SupportStatus | None,
) -> None:
    with pytest.raises(ValueError, match="verification supports"):
        QueryResult(
            QueryLanguage.EN, QueryOutcome.ANSWERED, answer_text=DRAFT, support_status=status
        )


@pytest.mark.parametrize("outcome", [CalculationOutcome.UNEXPLAINED, CalculationOutcome.DECLINED])
def test_the_domain_refuses_an_explanation_without_a_verified_result(
    outcome: CalculationOutcome,
) -> None:
    with pytest.raises(ValueError, match="verification supports"):
        CalculationResult(outcome, date(2026, 6, 30), explanation_text=DRAFT)


@pytest.mark.parametrize(
    ("outcome", "status"), list(itertools.product(QueryOutcome, [*SupportStatus, None]))
)
def test_a_stored_answer_is_shown_only_when_verified(
    outcome: QueryOutcome, status: SupportStatus | None
) -> None:
    query = TaxQuery(
        uuid4(),
        uuid4(),
        uuid4(),
        "q",
        RunStatus.COMPLETED,
        NOW,
        answer_text=DRAFT,
        support_status=status,
        outcome=outcome,
    )

    shown = QuestionResponse.of_view(QueryView(query, ())).answer

    verified = status is SupportStatus.SUPPORTED and outcome in {
        QueryOutcome.ANSWERED,
        QueryOutcome.DEGRADED_RETRIEVAL,
    }
    # A general reply ("hello") is the one unverified text shown, and only with no verdict.
    general = outcome is QueryOutcome.GENERAL_REPLY and status is None
    assert shown == (DRAFT if verified or general else None)


@pytest.mark.parametrize("outcome", [*CalculationOutcome, None])
def test_a_stored_explanation_is_shown_only_when_verified(
    outcome: CalculationOutcome | None,
) -> None:
    calculation = TaxCalculation(
        uuid4(),
        uuid4(),
        "salary_tax",
        2026,
        {},
        RunStatus.COMPLETED,
        NOW,
        result=Decimal(1),
        outcome=outcome,
        explanation_text=DRAFT,
    )

    shown = CalculationResponse.of_view(CalculationView(calculation, ())).explanation

    assert shown == (DRAFT if outcome is CalculationOutcome.CALCULATED else None)
