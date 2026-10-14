"""The semantic matcher: payer recognised by meaning, with BGE-M3 embeddings.

It compares what the month should be ("salary from <employer>") with what
the record says, as vectors, so a narration in Urdu script or one that says
"pay" for "salary" can still be recognised. It only ever sees MASKED text:
the caller masks every text before it reaches this module, so the embedding
service never receives an identifier (brief section 8).

Raw cosine similarity between unrelated short texts is well above zero, so
it is rescaled: at or below ``SIMILARITY_FLOOR`` counts as no evidence.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from finbot.domain.enums import MatchMethod
from finbot.interfaces.embedding_service import IEmbeddingService, Vector
from finbot.services.reconciliation.matching import CandidatePair, MethodScore, scored

SIMILARITY_FLOOR = 0.35
# UC-08 E3.4: texts are embedded in batches of at most this many.
EMBEDDING_BATCH = 5_000


def entry_text(employer: str) -> str:
    """What an expected credit is about, before masking."""
    return f"salary from {employer}"


def record_text(description: str, counterparty: str | None) -> str:
    """What a record says, before masking."""
    return f"{counterparty} {description}" if counterparty else description


class SemanticMatcher:
    """Embeds each distinct text once per run."""

    def __init__(self, embeddings: IEmbeddingService) -> None:
        """Raises ``EmbeddingUnavailableError`` from ``scores`` when the model is down."""
        self._embeddings = embeddings

    async def scores(
        self,
        pairs: Sequence[CandidatePair],
        masked: Mapping[str, str],
        tolerance: float,
    ) -> tuple[MethodScore, ...]:
        """A score for every pair; ``masked`` maps an entry ref or record id to masked text."""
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
    return max(0.0, min(1.0, (cosine - SIMILARITY_FLOOR) / (1.0 - SIMILARITY_FLOOR)))
