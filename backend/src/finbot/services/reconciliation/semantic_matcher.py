from __future__ import annotations

from collections.abc import Mapping, Sequence

from finbot.domain.enums import DocumentType, MatchMethod
from finbot.interfaces.embedding_service import IEmbeddingService, Vector
from finbot.services.reconciliation.matching import (
    CandidatePair,
    ExpectedEntry,
    MethodScore,
    entry_amount_closeness,
    scored,
)

SIMILARITY_FLOOR = 0.45
SIMILARITY_CEILING = 0.70
EMBEDDING_BATCH = 5_000
_PURPOSE = {
    DocumentType.SALARY_CERTIFICATE: "salary from",
    DocumentType.WITHHOLDING_CERTIFICATE: "payment from",
    DocumentType.INVOICE: "payment to",
}


def worth_embedding(pair: CandidatePair, tolerance: float) -> bool:
    expected = pair.entry.expected_amount
    return expected is None or entry_amount_closeness(pair.entry, pair.record.amount, tolerance) > 0


def entry_text(entry: ExpectedEntry) -> str:
    return f"{_PURPOSE.get(entry.kind, 'payment')} {entry.party}"


def record_text(description: str, counterparty: str | None) -> str:
    return f"{counterparty} {description}" if counterparty else description


class SemanticMatcher:
    def __init__(self, embeddings: IEmbeddingService) -> None:
        self._embeddings = embeddings

    async def scores(
        self,
        pairs: Sequence[CandidatePair],
        masked: Mapping[str, str],
        tolerance: float,
    ) -> tuple[MethodScore, ...]:
        pairs = [pair for pair in pairs if worth_embedding(pair, tolerance)]
        texts = sorted({masked[key] for pair in pairs for key in _keys(pair)})
        vectors: dict[str, Vector] = {}
        for start in range(0, len(texts), EMBEDDING_BATCH):
            batch = texts[start : start + EMBEDDING_BATCH]
            vectors.update(zip(batch, await self._embeddings.embed(batch), strict=True))
        found: list[MethodScore] = []
        for pair in pairs:
            left, right = (vectors[masked[key]] for key in _keys(pair))
            identity = _rescaled(sum(a * b for a, b in zip(left, right, strict=True)))
            found.append(scored(pair, MatchMethod.SEMANTIC, identity=identity, tolerance=tolerance))
        return tuple(found)


def _keys(pair: CandidatePair) -> tuple[str, str]:
    return pair.entry.ref, str(pair.record.record_id)


def _rescaled(cosine: float) -> float:
    span = SIMILARITY_CEILING - SIMILARITY_FLOOR
    return max(0.0, min(1.0, (cosine - SIMILARITY_FLOOR) / span))
