from __future__ import annotations

from typing import TypedDict
from uuid import UUID

from finbot.domain.models.explanation import Draft, VerificationOutcome
from finbot.domain.models.tax import CalculationResult, QueryResult, TaxCalculation, TaxQuery
from finbot.orchestration.evidence_retrieval import RetrievalOutcome
from finbot.services.reasoning.explanation_drafter import Exchange, WorkingLine
from finbot.services.reasoning.router import Route
from finbot.services.reasoning.rules.base import RuleResult, SalaryTaxInputs, SalaryTaxRule


class QuestionState(TypedDict, total=False):
    query_id: UUID
    query: TaxQuery
    history: tuple[Exchange, ...]
    route: Route
    english: str
    retrieval: RetrievalOutcome
    draft: Draft
    verification: VerificationOutcome
    result: QueryResult


class CalculationState(TypedDict, total=False):
    calculation_id: UUID
    calculation: TaxCalculation
    inputs: SalaryTaxInputs
    retrieval: RetrievalOutcome
    rule: SalaryTaxRule
    rule_result: RuleResult
    working: tuple[WorkingLine, ...]
    draft: Draft
    verification: VerificationOutcome
    result: CalculationResult
