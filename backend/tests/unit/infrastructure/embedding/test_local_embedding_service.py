"""The local embedding service reports a missing model instead of downloading it."""

from __future__ import annotations

import pytest

from finbot.infrastructure.embedding.local_embedding_service import LocalEmbeddingService
from finbot.interfaces.embedding_service import EmbeddingUnavailableError


async def test_a_model_missing_from_the_cache_is_unavailable_not_downloaded() -> None:
    service = LocalEmbeddingService("finbot-tests/not-a-cached-model", revision="main")

    with pytest.raises(EmbeddingUnavailableError):
        await service.embed(["salary"])


async def test_no_texts_return_no_vectors_without_loading() -> None:
    assert await LocalEmbeddingService("finbot-tests/not-a-cached-model").embed([]) == []


def test_a_longer_view_shares_the_loaded_model() -> None:
    service = LocalEmbeddingService("finbot-tests/not-a-cached-model")

    longer = service.with_max_sequence_tokens(512)

    assert longer is not service
    assert longer._shared is service._shared
    assert (longer._max_sequence_tokens, service._max_sequence_tokens) == (512, 128)
