"""IEmbeddingService on a local BGE-M3, through sentence-transformers.

The model runs inside the worker, so no text leaves the machine; the caller
masks every text first anyway, so moving to a hosted model later would not
change what such a model could see (brief section 8). The revision is pinned:
a silently updated model would change every semantic score.

As with the PII masker, weights are read from the local cache only. Fetching
them is the explicit ``prepare_models`` step, which downloads just the files
the sentence-transformers model needs (about 2.3 GB) and not the ONNX copy.
Encoding is CPU-bound, so it runs in a thread and never blocks the event loop.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any

from finbot.interfaces.embedding_service import EmbeddingUnavailableError, Vector

BGE_M3 = "BAAI/bge-m3"
# A Hugging Face commit id, not a credential.
BGE_M3_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # pragma: allowlist secret
MODEL_FILES = (
    "config.json",
    "config_sentence_transformers.json",
    "modules.json",
    "sentence_bert_config.json",
    "1_Pooling/config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "sentencepiece.bpe.model",
    "pytorch_model.bin",
)
# Narrations are short; capping the sequence keeps a stray long cell from dominating a batch.
MAX_SEQUENCE_TOKENS = 128
ENCODE_BATCH = 32


class LocalEmbeddingService:
    """Loads on first use; encoding is serialised, as the model is shared."""

    def __init__(
        self,
        model_name: str = BGE_M3,
        revision: str = BGE_M3_REVISION,
        *,
        allow_download: bool = False,
    ) -> None:
        """Nothing loads until the first texts arrive (or ``warm_up``)."""
        self._model_name = model_name
        self._revision = revision
        self._allow_download = allow_download
        self._lock = threading.Lock()
        self._model: Any = None

    def warm_up(self) -> None:
        """Fetch (when allowed) and load the model now."""
        with self._lock:
            self._load()

    async def embed(self, texts: list[str]) -> list[Vector]:
        """Unit-length vectors, one per text."""
        if not texts:
            return []
        return await asyncio.to_thread(self._encode, texts)

    def _encode(self, texts: list[str]) -> list[Vector]:
        with self._lock:
            model = self._load()
            try:
                vectors = model.encode(
                    texts,
                    batch_size=ENCODE_BATCH,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )
            except (RuntimeError, ValueError) as error:
                raise EmbeddingUnavailableError(
                    f"encoding failed ({type(error).__name__})"
                ) from None
        return [tuple(float(value) for value in row) for row in vectors]

    def _load(self) -> Any:  # noqa: ANN401 - sentence-transformers models are loosely typed
        if self._model is not None:
            return self._model
        try:
            if self._allow_download:
                from huggingface_hub import snapshot_download  # noqa: PLC0415

                snapshot_download(
                    self._model_name, revision=self._revision, allow_patterns=list(MODEL_FILES)
                )
            from sentence_transformers import SentenceTransformer  # noqa: PLC0415

            model = SentenceTransformer(
                self._model_name, revision=self._revision, local_files_only=True, device="cpu"
            )
        except OSError as error:
            raise EmbeddingUnavailableError(
                f"embedding model not available ({type(error).__name__})"
            ) from None
        model.max_seq_length = MAX_SEQUENCE_TOKENS
        self._model = model
        return model
