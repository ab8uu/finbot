"""Brief section 9: no unmasked identifier reaches the embedding service.

The semantic branch of a reconciliation run masks every narration with the
real GLiNER masker before the embedding service sees it. Here each PII
sample - English, Urdu and Roman Urdu - is a statement narration, and a spy
stands in for the embedding service to record exactly what it was sent.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest

from finbot.interfaces.embedding_service import Vector
from finbot.orchestration.nodes.reconciliation.match import masked_texts
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker
from finbot.services.reconciliation.matching import CandidatePair, CandidateRecord, ExpectedCredit
from finbot.services.reconciliation.semantic_matcher import SemanticMatcher
from tests.models.conftest import pii_samples

pytestmark = [
    pytest.mark.models,
    pytest.mark.filterwarnings("ignore:`torch.jit.script` is deprecated:FutureWarning"),
    pytest.mark.filterwarnings("ignore:The `resume_download` argument is deprecated:UserWarning"),
]

NET = Decimal("261166.00")


class SpyEmbeddings:
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def embed(self, texts: list[str]) -> list[Vector]:
        self.sent.extend(texts)
        return [(1.0, 0.0) for _ in texts]


def _pair(narration: str) -> CandidatePair:
    entry = ExpectedCredit("doc:2025-07", uuid4(), "2025-07", "Areeb Nawaz Khokhar", NET)
    record = CandidateRecord(uuid4(), uuid4(), 2, date(2025, 7, 28), NET, narration, None)
    return CandidatePair(entry, record)


@pytest.mark.parametrize("sample", pii_samples(), ids=lambda sample: sample["language"])
async def test_no_identifier_in_a_narration_reaches_the_embedding_service(
    masker: GlinerPiiMasker, sample: dict[str, Any]
) -> None:
    spy = SpyEmbeddings()
    pairs = [_pair(sample["text"])]

    await SemanticMatcher(spy).scores(pairs, masked_texts(masker, pairs), tolerance=0.1)

    leaked = [
        identifier["value"]
        for identifier in sample["identifiers"]
        for text in spy.sent
        if identifier["value"].replace(" ", "") in text.replace(" ", "")
    ]
    assert spy.sent
    assert leaked == []
