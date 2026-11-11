"""The semantic matcher: payer recognised by meaning, with BGE-M3 embeddings.

It compares what the month should be ("salary from <employer>") with what
the record says, as vectors, so a narration in Urdu script or one that says
"pay" for "salary" can still be recognised. It only ever sees MASKED text:
the caller masks every text before it reaches this module, so the embedding
service never receives an identifier (brief section 8).

Raw cosine similarity between short texts is never near zero: measured on
BGE-M3, unrelated narrations score 0.35-0.47 against a salary description
and the same payer 0.66-0.73 (in English, Urdu and Roman Urdu alike). The
similarity is therefore rescaled linearly from ``SIMILARITY_FLOOR`` (no
evidence) to ``SIMILARITY_CEILING`` (full evidence).

Embedding is the expensive step - about ten texts a second on a laptop CPU -
so only pairs whose amount already lies within the run's tolerance are
embedded. That keeps the semantic matcher independent of the other two (it
still runs in parallel with them) while keeping a 5,000-record run inside
UC-08's two minutes; recognising a payer the other methods missed is only
useful where the amount makes the pair plausible in the first place.
"""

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
# UC-08 E3.4: texts are embedded in batches of at most this many.
EMBEDDING_BATCH = 5_000
_PURPOSE = {
    DocumentType.SALARY_CERTIFICATE: "salary from",
    DocumentType.WITHHOLDING_CERTIFICATE: "payment from",
    DocumentType.INVOICE: "payment to",
}


def worth_embedding(pair: CandidatePair, tolerance: float) -> bool:
    """Only pairs whose amount is within the tolerance (or not certified) are embedded."""
    expected = pair.entry.expected_amount
    return expected is None or entry_amount_closeness(pair.entry, pair.record.amount, tolerance) > 0


def entry_text(entry: ExpectedEntry) -> str:
    """What an expected entry is about, before masking: "salary from <employer>"."""
    return f"{_PURPOSE.get(entry.kind, 'payment')} {entry.party}"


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
        """A score for each pair worth embedding; ``masked`` maps a ref or record id to text."""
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
