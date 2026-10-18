"""IEmbeddingService on a local BGE-M3, through sentence-transformers.

The model is FinBot's fine-tuned BGE-M3 (SRS 3.5): trained on tax questions
in English, Urdu and Roman Urdu for retrieval, and measured to match
reconciliation's narrations at least as well as the pretrained model
(docs/decisions.md). One model serves both, so the worker holds one copy.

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
import copy
import threading
from typing import Any

from finbot.interfaces.embedding_service import EmbeddingUnavailableError, Vector

BGE_M3 = "BAAI/bge-m3"
# Hugging Face commit ids, not credentials.
BGE_M3_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # pragma: allowlist secret
# BGE-M3 fine-tuned on FinBot's tax questions (SRS 3.5; training/bge_m3), for retrieval.
FINBOT_BGE_M3 = "ab8u/bge-m3-finbot-retrieval"
FINBOT_BGE_M3_REVISION = "1a1569bfef35b66ac7df16e2f1f78722028a0cda"  # pragma: allowlist secret
# What either repository needs for sentence-transformers; a pattern a repository lacks
# is skipped. The pretrained one ships PyTorch weights, the fine-tuned one safetensors.
MODEL_FILES = (
    "config.json",
    "config_sentence_transformers.json",
    "modules.json",
    "sentence_bert_config.json",
    "1_Pooling/config.json",
    "2_Normalize/config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "sentencepiece.bpe.model",
    "pytorch_model.bin",
    "model.safetensors",
)
# Narrations are short; capping the sequence keeps a stray long cell from dominating a batch.
MAX_SEQUENCE_TOKENS = 128
# Provision excerpts run to a few hundred tokens; questions are shorter.
PROVISION_SEQUENCE_TOKENS = 512
ENCODE_BATCH = 32


class _SharedModel:
    """One loaded model and the lock that serialises its use, shared by every view of it."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.model: Any = None


class LocalEmbeddingService:
    """Loads on first use; encoding is serialised, as the model is shared."""

    def __init__(
        self,
        model_name: str = FINBOT_BGE_M3,
        revision: str = FINBOT_BGE_M3_REVISION,
        *,
        allow_download: bool = False,
        max_sequence_tokens: int = MAX_SEQUENCE_TOKENS,
    ) -> None:
        """Nothing loads until the first texts arrive (or ``warm_up``)."""
        self._model_name = model_name
        self._revision = revision
        self._allow_download = allow_download
        self._max_sequence_tokens = max_sequence_tokens
        self._shared = _SharedModel()

    @property
    def model_id(self) -> str:
        """The model and the revision it is pinned to, as recorded with an index built by it."""
        return f"{self._model_name}@{self._revision}"

    def with_max_sequence_tokens(self, tokens: int) -> LocalEmbeddingService:
        """The same loaded model, truncating texts at a different length.

        Retrieval embeds provision text, which is longer than the narrations
        reconciliation compares; sharing the model keeps one 2 GB copy in memory.
        """
        view = copy.copy(self)
        view._max_sequence_tokens = tokens
        return view

    def warm_up(self) -> None:
        """Fetch (when allowed) and load the model now."""
        with self._shared.lock:
            self._load()

    async def embed(self, texts: list[str]) -> list[Vector]:
        """Unit-length vectors, one per text."""
        if not texts:
            return []
        return await asyncio.to_thread(self._encode, texts)

    def _encode(self, texts: list[str]) -> list[Vector]:
        with self._shared.lock:
            model = self._load()
            model.max_seq_length = self._max_sequence_tokens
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
        if self._shared.model is not None:
            return self._shared.model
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
        self._shared.model = model
        return model
