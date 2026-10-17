"""The real BGE-M3 on statement narrations (UC-08 step 6, semantic matching)."""

from __future__ import annotations

import math

import pytest

from finbot.infrastructure.embedding.local_embedding_service import LocalEmbeddingService
from finbot.interfaces.embedding_service import Vector

pytestmark = [
    pytest.mark.models,
    pytest.mark.filterwarnings("ignore:`resume_download` is deprecated:FutureWarning"),
]

SALARY = "salary from Zarnab Textile Mills (Private) Limited"
SAME_PAYER = (
    "SALARY CREDIT ZARNAB TEXTILE MILLS PVT LTD 2025-07",
    "تنخواہ زرناب ٹیکسٹائل ملز",
    "tankhwah zarnab textile",
)
UNRELATED = ("ATM CASH WITHDRAWAL", "ELECTRICITY BILL PAYMENT CITY POWER DISTRIBUTION CO")


def _cosine(left: Vector, right: Vector) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


async def test_vectors_have_unit_length(embeddings: LocalEmbeddingService) -> None:
    (vector,) = await embeddings.embed([SALARY])

    assert math.isclose(math.sqrt(_cosine(vector, vector)), 1.0, rel_tol=1e-4)


async def test_the_same_payer_is_closer_than_any_unrelated_narration_in_every_script(
    embeddings: LocalEmbeddingService,
) -> None:
    salary, *others = await embeddings.embed([SALARY, *SAME_PAYER, *UNRELATED])
    same, unrelated = others[: len(SAME_PAYER)], others[len(SAME_PAYER) :]

    assert min(_cosine(salary, v) for v in same) > max(_cosine(salary, v) for v in unrelated)
