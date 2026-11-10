"""Nodes: UC-11 steps 2-10, from the confirmed inputs to the recorded result.

The figure comes only from the rule (R2). ``RetrieveForCalculation`` finds
the provisions in force on the last day of the tax year (step 2, UC-12),
``SelectRule`` picks the one version in force on that date and declines when
it is missing or blocked (step 3, E1.3, E3.3), ``ExecuteRule`` runs it and
declines a scenario it does not cover (step 7, FR-TAX-04), and
``CrossCheck`` confirms that every provision the rule encodes was retrieved
as the version in force on that date (step 8) - a rule whose law the
knowledge base does not confirm is declined, never shown. ``ExplainResult``
and ``VerifyExplanation`` draft and verify the explanation (step 9): the
figure and its steps are shown either way, the explanation only if
SUPPORTED (UNEXPLAINED otherwise, or when no model answers).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any
from uuid import UUID, uuid4

import structlog

from finbot.domain.enums import (
    AuditAction,
    CalculationOutcome,
    RetrievalMode,
    RetrievalPurpose,
)
from finbot.domain.models.audit import calculation_event
from finbot.domain.models.knowledge_base import RetrievedEvidence
from finbot.domain.models.tax import (
    CalculationResult,
    CalculationStep,
    TaxCalculation,
    VerificationResult,
)
from finbot.domain.tax_year import tax_year_end
from finbot.interfaces.llm_service import LlmUnavailableError
from finbot.orchestration.evidence_retrieval import RetrievalDeclinedError, RetrievalRequest
from finbot.orchestration.nodes.reasoning.dependencies import (
    ReasoningDependencies,
    SubjectGoneError,
)
from finbot.orchestration.nodes.reasoning.records import (
    CLAIMS_NOT_SUPPORTED,
    NO_RELEVANT_EVIDENCE,
    case_summary,
    cited_evidence_ids,
    verification_notes,
)
from finbot.orchestration.reasoning_state import CalculationState
from finbot.services.reasoning.calculation_types import CALCULATION_TYPES, inputs_from_stored
from finbot.services.reasoning.explanation_drafter import WorkingLine
from finbot.services.reasoning.rule_registry import RuleUnavailableError
from finbot.services.reasoning.rules.base import RuleInputError, UnsupportedScenarioError

# Why a calculation was declined (E1.3); stable codes the client shows.
INVALID_INPUTS = "invalid_inputs"
NO_SUPPORTED_RULE = "no_supported_rule"
RULE_BLOCKED = "rule_blocked"
UNSUPPORTED_SCENARIO = "unsupported_scenario"
PROVISIONS_NOT_CONFIRMED = "provisions_not_confirmed"
# Enough room for the rule's own provisions next to what they cite.
CALCULATION_TOP_K = 8

_logger = structlog.get_logger(__name__)


class StartCalculation:
    """Move the calculation to Running and read its stored inputs."""

    def __init__(self, dependencies: ReasoningDependencies) -> None:
        """Dependencies are shared by every calculation."""
        self._deps = dependencies

    async def __call__(self, state: CalculationState) -> CalculationState:
        """The calculation and its inputs as the rule takes them."""
        async with self._deps.unit_of_work() as unit:
            found = await unit.tax.get_calculation(state["calculation_id"], for_update=True)
            if found is None or found.is_finished:
                raise SubjectGoneError(str(state["calculation_id"]))
            calculation = found.started()
            await unit.tax.save_calculation(calculation)
            await unit.commit()
        try:
            inputs = inputs_from_stored(calculation.input_values)
        except RuleInputError:
            return {"calculation": calculation, "result": _declined(calculation, INVALID_INPUTS)}
        return {"calculation": calculation, "inputs": inputs}


class RetrieveForCalculation:
    """UC-11 step 2: the provisions the calculation applies, in force at year end."""

    def __init__(self, dependencies: ReasoningDependencies) -> None:
        """Dependencies are shared by every calculation."""
        self._deps = dependencies

    async def __call__(self, state: CalculationState) -> CalculationState:
        """The evidence, or a declined result when there is none."""
        calculation = state["calculation"]
        kind = CALCULATION_TYPES.get(calculation.rule_id)
        if kind is None:
            return {"result": _declined(calculation, NO_SUPPORTED_RULE)}
        request = RetrievalRequest(
            user_id=calculation.user_id,
            masked_query=kind.retrieval_query(calculation.tax_year),
            purpose=RetrievalPurpose.CALCULATION,
            selected_tax_year=calculation.tax_year,
            topics=kind.topics,
            top_k=CALCULATION_TOP_K,
        )
        try:
            retrieved = await self._deps.retrieval.retrieve(request)
        except RetrievalDeclinedError as declined:
            return {"result": _declined(calculation, declined.reason.value)}
        if retrieved.must_escalate:
            return {"result": _declined(calculation, NO_RELEVANT_EVIDENCE)}
        return {"retrieval": retrieved}


class SelectRule:
    """UC-11 step 3: the version in force on the effective date, never a neighbour (E3.3)."""

    def __init__(self, dependencies: ReasoningDependencies) -> None:
        """Dependencies are shared by every calculation."""
        self._deps = dependencies

    async def __call__(self, state: CalculationState) -> CalculationState:
        """The rule version, or a declined result naming why there is none."""
        calculation, retrieved = state["calculation"], state["retrieval"]
        day = retrieved.effective_date.value
        try:
            return {"rule": self._deps.rules.select(calculation.rule_id, day)}
        except RuleUnavailableError as missing:
            reason = RULE_BLOCKED if missing.blocked else NO_SUPPORTED_RULE
            return {"result": _declined(calculation, reason, retrieved.evidence, day)}


class ExecuteRule:
    """UC-11 step 7: the rule's result and every step of its working."""

    async def __call__(self, state: CalculationState) -> CalculationState:
        """The result, or a declined one for a scenario the rule does not cover."""
        calculation, rule, retrieved = state["calculation"], state["rule"], state["retrieval"]
        day = retrieved.effective_date.value
        try:
            result = rule.compute(state["inputs"])
        except UnsupportedScenarioError:
            reason = UNSUPPORTED_SCENARIO
        except RuleInputError:
            reason = INVALID_INPUTS
        else:
            working = tuple(WorkingLine(s.description, f"{s.amount:,.2f}") for s in result.steps)
            return {"rule_result": result, "working": working}
        return {"result": _declined(calculation, reason, retrieved.evidence, day)}


class CrossCheck:
    """UC-11 step 8: the knowledge base confirms the law the rule encodes, on that date."""

    async def __call__(self, state: CalculationState) -> CalculationState:
        """Nothing when confirmed; a declined result naming the unconfirmed provisions."""
        calculation, rule, retrieved = state["calculation"], state["rule"], state["retrieval"]
        found = {item.provision.version_id for item in retrieved.evidence}
        missing = [version for version in rule.provisions if version not in found]
        if not missing:
            return {}
        _logger.warning(
            "tax_calculation_provisions_not_confirmed",
            calculation_id=str(calculation.calculation_id),
            rule_version=rule.version,
            missing=missing,
        )
        day = retrieved.effective_date.value
        return {
            "result": _declined(
                calculation,
                PROVISIONS_NOT_CONFIRMED,
                retrieved.evidence,
                day,
                missing_provisions=missing,
            )
        }


class ExplainResult:
    """UC-11 step 9, drafting: how the result follows from the law."""

    def __init__(self, dependencies: ReasoningDependencies) -> None:
        """Dependencies are shared by every calculation."""
        self._deps = dependencies

    async def __call__(self, state: CalculationState) -> CalculationState:
        """The draft; without a model the result is shown unexplained (E2.4's analogue)."""
        rule, retrieved = state["rule"], state["retrieval"]
        try:
            draft = await self._deps.drafter.draft_calculation(
                rule_name=f"{rule.rule_id} {rule.version}",
                tax_year=rule.tax_year,
                working=state["working"],
                evidence=retrieved.evidence,
            )
        except LlmUnavailableError as error:
            _logger.warning("tax_calculation_model_unavailable", reason=str(error))
            return {"result": _calculated(state, CalculationOutcome.UNEXPLAINED)}
        return {"draft": draft}


class VerifyExplanation:
    """UC-11 step 9, verifying: only a SUPPORTED explanation is shown."""

    def __init__(self, dependencies: ReasoningDependencies) -> None:
        """Dependencies are shared by every calculation."""
        self._deps = dependencies

    async def __call__(self, state: CalculationState) -> CalculationState:
        """CALCULATED with the explanation, or UNEXPLAINED with a case summary."""
        retrieved, draft = state["retrieval"], state["draft"]
        working = [f"{line.description}: Rs. {line.amount}" for line in state["working"]]
        verdict = await self._deps.verifier.verify(
            draft,
            retrieved.evidence,
            working=working,
            degraded=retrieved.mode is not RetrievalMode.FULL,
        )
        if verdict.supported:
            result = _calculated(
                state,
                CalculationOutcome.CALCULATED,
                explanation_text=draft.answer,
                cited=cited_evidence_ids(retrieved.evidence, verdict.cited_refs),
            )
        else:
            calculation = state["calculation"]
            result = _calculated(
                state,
                CalculationOutcome.UNEXPLAINED,
                escalation_payload=case_summary(
                    CLAIMS_NOT_SUPPORTED,
                    evidence=retrieved.evidence,
                    verification=verdict,
                    rule_id=calculation.rule_id,
                    rule_version=state["rule"].version,
                    tax_year=calculation.tax_year,
                    inputs=dict(calculation.input_values),
                ),
            )
        return {"verification": verdict, "result": result}


class RecordCalculation:
    """UC-11 post-conditions: the execution, explanation, citations and audit entry together."""

    def __init__(self, dependencies: ReasoningDependencies) -> None:
        """Dependencies are shared by every calculation."""
        self._deps = dependencies

    async def __call__(self, state: CalculationState) -> CalculationState:
        """A calculation finished meanwhile (consent withdrawn) is left as it is."""
        result, now = state["result"], self._deps.clock.now()
        verdict, draft = state.get("verification"), state.get("draft")
        async with self._deps.unit_of_work() as unit:
            found = await unit.tax.get_calculation(state["calculation_id"], for_update=True)
            if found is None or found.is_finished:
                raise SubjectGoneError(str(state["calculation_id"]))
            await unit.tax.save_calculation(found.completed(now, result))
            if verdict is not None and draft is not None:
                await unit.tax.add_verification(
                    VerificationResult(
                        result_id=uuid4(),
                        support_status=verdict.support_status,
                        verification_notes=verification_notes(verdict, model=draft.model),
                        verified_at=now,
                        calculation_id=found.calculation_id,
                    )
                )
            retrieved = state.get("retrieval")
            declined = result.outcome is CalculationOutcome.DECLINED
            await unit.audit.record(
                calculation_event(
                    AuditAction.TAX_CALCULATION_DECLINED
                    if declined
                    else AuditAction.TAX_CALCULATION_COMPLETED,
                    now,
                    actor_id=found.user_id,
                    calculation_id=found.calculation_id,
                    outcome=result.outcome.value,
                    rule_id=found.rule_id,
                    rule_version=result.rule_version,
                    tax_year=found.tax_year,
                    effective_date=result.effective_date.isoformat(),
                    retrieval_id=None if retrieved is None else str(retrieved.retrieval_id),
                    reason=None
                    if result.escalation_payload is None
                    else str(result.escalation_payload.get("reason")),
                    failures=[] if verdict is None else list(verdict.failures),
                    citations=[str(c) for c in result.citations],
                )
            )
            await unit.commit()
        _logger.info(
            "tax_calculation_recorded",
            calculation_id=str(state["calculation_id"]),
            outcome=result.outcome.value,
            rule_version=result.rule_version,
        )
        return {}


def _declined(
    calculation: TaxCalculation,
    reason: str,
    evidence: Sequence[RetrievedEvidence] = (),
    effective_date: date | None = None,
    *,
    missing_provisions: Sequence[str] = (),
) -> CalculationResult:
    """E1.3: no figure, and a case summary a professional could pick up."""
    day = effective_date or tax_year_end(calculation.tax_year)
    return CalculationResult(
        outcome=CalculationOutcome.DECLINED,
        effective_date=day,
        escalation_payload=case_summary(
            reason,
            evidence=evidence,
            rule_id=calculation.rule_id,
            tax_year=calculation.tax_year,
            effective_date=day.isoformat(),
            inputs=dict(calculation.input_values),
            missing_provisions=list(missing_provisions),
        ),
    )


def _calculated(
    state: CalculationState,
    outcome: CalculationOutcome,
    *,
    explanation_text: str | None = None,
    cited: tuple[UUID, ...] = (),
    escalation_payload: Mapping[str, Any] | None = None,
) -> CalculationResult:
    """The rule's figure and steps; cited first are the provisions the rule encodes."""
    rule, retrieved, computed = state["rule"], state["retrieval"], state["rule_result"]
    by_version = {item.provision.version_id: item.evidence_id for item in retrieved.evidence}
    citations = tuple(dict.fromkeys([*(by_version[v] for v in rule.provisions), *cited]))
    return CalculationResult(
        outcome=outcome,
        effective_date=retrieved.effective_date.value,
        rule_version=rule.version,
        result=computed.tax,
        balance=computed.balance,
        steps=tuple(CalculationStep(s.description, s.amount) for s in computed.steps),
        explanation_text=explanation_text,
        escalation_payload=escalation_payload,
        citations=citations,
    )
