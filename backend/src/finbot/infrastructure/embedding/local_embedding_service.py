from __future__ import annotations

import asyncio
import copy
import threading
from typing import Any

from finbot.interfaces.embedding_service import EmbeddingUnavailableError, Vector

BGE_M3 = "BAAI/bge-m3"
BGE_M3_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # pragma: allowlist secret
FINBOT_BGE_M3 = "ab8u/bge-m3-finbot-retrieval"
FINBOT_BGE_M3_REVISION = "1a1569bfef35b66ac7df16e2f1f78722028a0cda"  # pragma: allowlist secret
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
MAX_SEQUENCE_TOKENS = 128
PROVISION_SEQUENCE_TOKENS = 512
ENCODE_BATCH = 32


class _SharedModel:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.model: Any = None


class LocalEmbeddingService:
    def __init__(
        self,
        model_name: str = FINBOT_BGE_M3,
        revision: str = FINBOT_BGE_M3_REVISION,
        *,
        allow_download: bool = False,
        max_sequence_tokens: int = MAX_SEQUENCE_TOKENS,
    ) -> None:
        self._model_name = model_name
        self._revision = revision
        self._allow_download = allow_download
        self._max_sequence_tokens = max_sequence_tokens
        self._shared = _SharedModel()

    @property
    def model_id(self) -> str:
        return f"{self._model_name}@{self._revision}"

    def with_max_sequence_tokens(self, tokens: int) -> LocalEmbeddingService:
        view = copy.copy(self)
        view._max_sequence_tokens = tokens
        return view

    def warm_up(self) -> None:
        with self._shared.lock:
            self._load()

    async def embed(self, texts: list[str]) -> list[Vector]:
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
