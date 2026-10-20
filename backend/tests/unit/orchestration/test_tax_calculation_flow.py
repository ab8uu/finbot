"""UC-11 end to end in the worker: the rule gives the figure; the explanation needs verifying."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from finbot.application.tax_calculation_service import SalaryTaxRequest
from finbot.domain.enums import AuditAction, CalculationOutcome, RunStatus, SupportStatus
from finbot.domain.models.user import User
from finbot.services.reasoning.rule_registry import RULES, RuleRegistry
from finbot.services.reasoning.rules import salary_tax_ty2026_v1
from finbot.services.reasoning.rules.base import WorkedCase
from tests.fakes.harness import Harness, build_harness
from tests.fakes.llm import answers_reply, draft_reply, verdicts_reply
from tests.fakes.reasoning import ReasoningHarness
from tests.unit.services.retrieval.knowledge_base import Stores, loaded_stores

TY2026 = salary_tax_ty2026_v1.RULE
EXPLANATION = "The salaried table gives Rs. 346,000 plus 30% of the amount above Rs. 3,200,000."
CLAIM = (
    "Above Rs. 3,200,000 the tax is Rs. 346,000 plus 30% of the excess.",
    ["E1"],
    "What is the tax on taxable income above Rs. 3,200,000?",
)


@pytest.fixture
async def stores() -> Stores:
    return await loaded_stores()


@pytest.fixture
def harness() -> Harness:
    return build_harness()


@pytest.fixture
async def user(harness: Harness) -> User:
    return await harness.register_verified()


def _explained(m5: ReasoningHarness, *, consistent: bool = True, text: str = EXPLANATION) -> None:
    m5.llm.queue("answer", draft_reply(text, CLAIM))
    m5.llm.queue("answers", answers_reply("Rs. 346,000 plus 30% of the amount above."))
    m5.llm.queue("verdicts", verdicts_reply(consistent))


def _reason(calculation: object) -> str:
    payload = calculation.escalation_payload  # type: ignore[attr-defined]
    assert payload is not None
    return str(payload["reason"])


async def test_the_rule_gives_the_figure_and_the_verified_explanation_comes_with_it(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    _explained(m5)

    calculation = await m5.calculate(user, 2026, "3600000")

    assert (calculation.status, calculation.outcome) == (
        RunStatus.COMPLETED,
        CalculationOutcome.CALCULATED,
    )
    assert (calculation.result, calculation.rule_version, calculation.effective_date) == (
        Decimal("466000.00"),
        "ty2026_v1",
        date(2026, 6, 30),
    )
    assert calculation.explanation_text == EXPLANATION
    assert calculation.steps[-1].description == "Income tax for the year"
    assert m5.evidence_versions(calculation.citations)[:2] == list(TY2026.provisions)
    (verdict,) = harness.store.state.tax.verifications
    assert (verdict.calculation_id, verdict.support_status) == (
        calculation.calculation_id,
        SupportStatus.SUPPORTED,
    )
    assert harness.store.state.audit[-1].action is AuditAction.TAX_CALCULATION_COMPLETED
    assert "Rs. 466,000.00" in m5.llm.prompts[0]


async def test_the_same_salary_is_taxed_by_each_years_own_law(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    m5.llm.unavailable = True

    earlier = await m5.calculate(user, 2026, "3600000")
    later = await m5.calculate(user, 2027, "3600000")

    assert (earlier.result, later.result) == (Decimal("466000.00"), Decimal("416000.00"))
    assert (earlier.rule_version, later.rule_version) == ("ty2026_v1", "ty2027_v1")


async def test_tax_already_deducted_is_credited_and_the_balance_kept(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    m5.llm.unavailable = True

    calculation = await m5.calculate(user, 2026, "3600000", deducted="500000")

    assert calculation.balance == Decimal("-34000.00")
    assert calculation.input_values["tax_already_deducted"] == "500000"


async def test_without_a_model_the_figure_is_shown_unexplained(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    m5.llm.unavailable = True

    calculation = await m5.calculate(user, 2026, "3600000")

    assert (calculation.outcome, calculation.result, calculation.explanation_text) == (
        CalculationOutcome.UNEXPLAINED,
        Decimal("466000.00"),
        None,
    )
    assert m5.evidence_versions(calculation.citations) == list(TY2026.provisions)


async def test_an_explanation_that_fails_verification_is_withheld_but_the_figure_stays(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    _explained(m5, consistent=False)

    calculation = await m5.calculate(user, 2026, "3600000")

    assert (calculation.outcome, calculation.explanation_text, calculation.result) == (
        CalculationOutcome.UNEXPLAINED,
        None,
        Decimal("466000.00"),
    )
    assert _reason(calculation) == "claims_not_supported"
    (verdict,) = harness.store.state.tax.verifications
    assert verdict.support_status is SupportStatus.ESCALATED


async def test_an_explanation_inventing_a_figure_is_withheld(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    m5.llm.queue("answer", draft_reply("You will get a refund of Rs. 12,345.", CLAIM))

    calculation = await m5.calculate(user, 2026, "3600000")

    assert calculation.outcome is CalculationOutcome.UNEXPLAINED
    assert len(m5.llm.prompts) == 1


async def test_income_that_is_not_mainly_salary_is_declined_with_a_case_summary(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)

    calculation = await m5.calculate(user, 2026, "3600000", salaried=False)

    assert (calculation.outcome, calculation.result) == (CalculationOutcome.DECLINED, None)
    assert _reason(calculation) == "unsupported_scenario"
    assert calculation.escalation_payload is not None
    assert calculation.escalation_payload["inputs"]["salary_exceeds_75_percent"] == "no"
    assert m5.llm.prompts == []
    assert harness.store.state.audit[-1].action is AuditAction.TAX_CALCULATION_DECLINED


async def test_a_blocked_version_declines_and_never_borrows_a_neighbouring_year(
    harness: Harness, stores: Stores, user: User
) -> None:
    broken = replace(
        TY2026, cases=(WorkedCase(Decimal(3_600_000), Decimal(1), "deliberately wrong"),)
    )
    rules = RuleRegistry([broken, *(r for r in RULES if r.tax_year != 2026)])
    m5 = ReasoningHarness(harness, stores, rules=rules)

    calculation = await m5.calculate(user, 2026, "3600000")

    assert (calculation.outcome, calculation.rule_version) == (CalculationOutcome.DECLINED, None)
    assert _reason(calculation) == "rule_blocked"


async def test_a_year_no_rule_covers_is_declined(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    m5.publish_knowledge_base(date(2028, 6, 30))

    calculation = await m5.calculate(user, 2028, "3600000")

    assert _reason(calculation) == "no_supported_rule"


async def test_a_year_the_knowledge_base_does_not_cover_is_declined(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)

    calculation = await m5.calculate(user, 2028, "3600000")

    assert _reason(calculation) == "date_outside_coverage"


async def test_a_rule_whose_law_the_knowledge_base_does_not_confirm_is_declined(
    harness: Harness, stores: Stores, user: User
) -> None:
    unconfirmed = replace(TY2026, provisions=(*TY2026.provisions, "ITO2001-S999-NOT-IN-FORCE"))
    rules = RuleRegistry([unconfirmed, *(r for r in RULES if r.tax_year != 2026)])
    m5 = ReasoningHarness(harness, stores, rules=rules)

    calculation = await m5.calculate(user, 2026, "3600000")

    assert _reason(calculation) == "provisions_not_confirmed"
    assert calculation.escalation_payload is not None
    assert calculation.escalation_payload["missing_provisions"] == ["ITO2001-S999-NOT-IN-FORCE"]


async def test_stored_inputs_that_no_longer_check_out_are_declined(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    requested = await m5.calculations.request(
        user.user_id,
        SalaryTaxRequest(2026, Decimal(1), True),
    )
    store = harness.store.state.tax.calculations
    store[requested.calculation_id] = replace(
        store[requested.calculation_id], input_values={"taxable_income": "abc"}
    )

    await m5.calculation_runner.run(harness.job_queue.calculations[-1])

    assert _reason(m5.calculation(requested.calculation_id)) == "invalid_inputs"


async def test_a_calculation_that_keeps_crashing_is_failed_with_a_stable_reason(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    stores.embeddings.fail = True
    stores.graph.fail = True
    requested = await m5.calculations.request(
        user.user_id, SalaryTaxRequest(2026, Decimal(1), True)
    )
    job_id = harness.job_queue.calculations[-1]

    outcomes = [(await m5.calculation_runner.run(job_id)).outcome for _ in range(3)]

    assert [o.value for o in outcomes] == ["retry", "retry", "gave_up"]
    failed = m5.calculation(requested.calculation_id)
    assert (failed.status, failed.failure_reason) == (RunStatus.FAILED, "retrieval_unavailable")
    assert harness.store.state.audit[-1].action is AuditAction.TAX_CALCULATION_FAILED
