"""The typed states the question and calculation graphs pass from node to node.

A node that settles what the user receives writes ``result``; the graph's
conditional edges send any state holding a result straight to the node that
records it, so every exit - out of scope, model unavailable, escalated,
answered - is recorded the same way. The raw question never enters a state:
it is unsealed and masked inside one node and only the masked text leaves it.
"""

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
    """One question's journey through UC-10 steps 2-7."""

    query_id: UUID
    query: TaxQuery
    history: tuple[Exchange, ...]
    route: Route
    # The masked question in English: what retrieval, drafting and verification read.
    english: str
    retrieval: RetrievalOutcome
    draft: Draft
    verification: VerificationOutcome
    result: QueryResult


class CalculationState(TypedDict, total=False):
    """One calculation's journey through UC-11 steps 2-9."""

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
