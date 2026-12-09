from __future__ import annotations

import asyncio
from collections.abc import Iterable

import structlog

from finbot.interfaces.embedding_service import EmbeddingUnavailableError
from finbot.interfaces.pii_masker import IPiiMasker, PiiMaskingError
from finbot.orchestration.nodes.reconciliation.dependencies import ReconciliationDependencies
from finbot.orchestration.reconciliation_state import ReconciliationState
from finbot.services.reconciliation.exact_matcher import exact_scores
from finbot.services.reconciliation.fuzzy_matcher import fuzzy_scores
from finbot.services.reconciliation.matching import CandidatePair
from finbot.services.reconciliation.semantic_matcher import (
    SemanticMatcher,
    entry_text,
    record_text,
    worth_embedding,
)

_logger = structlog.get_logger(__name__)


class ExactMatch:
    async def __call__(self, state: ReconciliationState) -> ReconciliationState:
        tolerance = state["thresholds"].amount_tolerance
        return {"exact": await asyncio.to_thread(exact_scores, state["pairs"], tolerance)}


class FuzzyMatch:
    async def __call__(self, state: ReconciliationState) -> ReconciliationState:
        tolerance = state["thresholds"].amount_tolerance
        return {"fuzzy": await asyncio.to_thread(fuzzy_scores, state["pairs"], tolerance)}


class SemanticMatch:
    def __init__(self, dependencies: ReconciliationDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: ReconciliationState) -> ReconciliationState:
        tolerance = state["thresholds"].amount_tolerance
        pairs = [pair for pair in state["pairs"] if worth_embedding(pair, tolerance)]
        try:
            masked = await asyncio.to_thread(masked_texts, self._deps.masker, pairs)
            scores = await SemanticMatcher(self._deps.embeddings).scores(pairs, masked, tolerance)
        except (PiiMaskingError, EmbeddingUnavailableError) as error:
            _logger.warning("semantic_matching_unavailable", reason=type(error).__name__)
            return {"semantic": (), "semantic_available": False}
        return {"semantic": scores, "semantic_available": True}


def masked_texts(masker: IPiiMasker, pairs: Iterable[CandidatePair]) -> dict[str, str]:
    raw: dict[str, str] = {}
    for pair in pairs:
        raw[pair.entry.ref] = entry_text(pair.entry)
        record = pair.record
        raw[str(record.record_id)] = record_text(record.description, record.counterparty)
    masked = {text: masker.mask(text).text for text in sorted(set(raw.values()))}
    return {key: masked[text] for key, text in raw.items()}
