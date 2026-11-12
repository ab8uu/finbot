"""The typed state the reconciliation graph passes from node to node.

Decrypted narrations and counterparties live only here, in the worker's
memory, for one run. The three matcher branches each write their own key,
so they can run in parallel without one overwriting another's results.
"""

from __future__ import annotations

from typing import TypedDict
from uuid import UUID

from finbot.domain.models.reconciliation import Thresholds
from finbot.services.reconciliation.certificate_figures import CertificateFigures
from finbot.services.reconciliation.discrepancy_classifier import ReconciliationResult
from finbot.services.reconciliation.document_figures import DocumentFigures
from finbot.services.reconciliation.matching import CandidatePair, CandidateRecord, MethodScore


class ReconciliationState(TypedDict, total=False):
    """One run's journey through UC-08 steps 4-9."""

    run_id: UUID
    user_id: UUID
    thresholds: Thresholds
    documents: tuple[CertificateFigures | DocumentFigures, ...]
    records: tuple[CandidateRecord, ...]
    aligned_count: int
    pairs: tuple[CandidatePair, ...]
    exact: tuple[MethodScore, ...]
    fuzzy: tuple[MethodScore, ...]
    semantic: tuple[MethodScore, ...]
    semantic_available: bool
    result: ReconciliationResult
