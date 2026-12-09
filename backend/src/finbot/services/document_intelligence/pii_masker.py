from __future__ import annotations

import re
import threading
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from finbot.interfaces.pii_masker import MaskedSpan, MaskedText, PiiMaskingError, PiiType
from finbot.services.document_intelligence.generic_references import is_generic_reference

DEFAULT_GLINER_MODEL = "ab8u/gliner-finbot-pii"
DEFAULT_GLINER_REVISION = (
    "f22e62c9cd8b387a32d9784fbad0d6e4b389c241"  # pragma: allowlist secret - a commit id
)
PRETRAINED_GLINER_MODEL = "urchade/gliner_multi_pii-v1"
DEFAULT_THRESHOLD = 0.3
MAX_CHUNK_CHARS = 1000

GLINER_LABELS: dict[str, PiiType] = {
    "person": PiiType.NAME,
    "national identity card number": PiiType.CNIC,
    "tax identification number": PiiType.NTN,
    "bank account number": PiiType.ACCOUNT,
    "email address": PiiType.EMAIL,
    "phone number": PiiType.PHONE,
    "address": PiiType.ADDRESS,
}

_DIGIT = r"[0-9\u0660-\u0669\u06f0-\u06f9]"
PATTERNS: tuple[tuple[PiiType, re.Pattern[str]], ...] = (
    (PiiType.CNIC, re.compile(rf"(?<!{_DIGIT}){_DIGIT}{{5}}-?{_DIGIT}{{7}}-?{_DIGIT}(?!{_DIGIT})")),
    (PiiType.NTN, re.compile(rf"(?<!{_DIGIT}){_DIGIT}{{7}}-{_DIGIT}(?!{_DIGIT})")),
    (PiiType.ACCOUNT, re.compile(r"(?i)\bPK\d{2}\s?[A-Z0-9]{4}(?:\s?\d{4}){4}\b")),
    (PiiType.EMAIL, re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    (
        PiiType.PHONE,
        re.compile(rf"(?<!{_DIGIT})(?:\+92|0)3{_DIGIT}{{2}}-?{_DIGIT}{{7}}(?!{_DIGIT})"),
    ),
)


@dataclass(frozen=True, slots=True)
class _Detection:
    start: int
    end: int
    pii_type: PiiType
    from_pattern: bool


class GlinerPiiMasker:
    def __init__(
        self,
        model_name: str = DEFAULT_GLINER_MODEL,
        threshold: float = DEFAULT_THRESHOLD,
        *,
        revision: str | None = DEFAULT_GLINER_REVISION,
        allow_download: bool = False,
    ) -> None:
        self._model_name = model_name
        self._revision = revision
        self._threshold = threshold
        self._allow_download = allow_download
        self._lock = threading.Lock()
        self._model: Any = None

    def warm_up(self) -> None:
        with self._lock:
            self._load()

    def mask(self, text: str) -> MaskedText:
        try:
            detections = [*find_pattern_spans(text), *self._model_spans(text)]
        except Exception as error:  # noqa: BLE001 - any model failure stops the pipeline
            raise PiiMaskingError(f"PII model failed ({type(error).__name__})") from None
        return apply_masks(text, detections)

    def _model_spans(self, text: str) -> Iterator[_Detection]:
        with self._lock:
            model = self._load()
            for offset, chunk in _chunks(text):
                for entity in model.predict_entities(
                    chunk, list(GLINER_LABELS), threshold=self._threshold
                ):
                    pii_type = GLINER_LABELS[entity["label"]]
                    found = chunk[int(entity["start"]) : int(entity["end"])]
                    if pii_type is PiiType.NAME and is_generic_reference(found):
                        continue
                    yield _Detection(
                        start=offset + int(entity["start"]),
                        end=offset + int(entity["end"]),
                        pii_type=pii_type,
                        from_pattern=False,
                    )

    def _load(self) -> Any:  # noqa: ANN401 - GLiNER is untyped
        if self._model is None:
            from gliner import GLiNER  # noqa: PLC0415

            self._model = GLiNER.from_pretrained(
                self._model_name,
                revision=self._revision,
                local_files_only=not self._allow_download,
            )
        return self._model


def find_pattern_spans(text: str) -> Iterator[_Detection]:
    for pii_type, pattern in PATTERNS:
        for match in pattern.finditer(text):
            yield _Detection(match.start(), match.end(), pii_type, from_pattern=True)


def apply_masks(text: str, detections: Sequence[_Detection]) -> MaskedText:
    merged = _merge(detections)
    pieces: list[str] = []
    cursor = 0
    for span in merged:
        pieces.extend((text[cursor : span.start], span.pii_type.placeholder))
        cursor = span.end
    pieces.append(text[cursor:])
    masked = "".join(pieces)
    if any(True for _ in find_pattern_spans(_without_placeholders(masked))):
        raise PiiMaskingError("an identifier survived masking")
    return MaskedText(text=masked, spans=tuple(merged))


def _merge(detections: Sequence[_Detection]) -> list[MaskedSpan]:
    ordered = sorted(detections, key=lambda d: (d.start, -d.end))
    merged: list[_Detection] = []
    for detection in ordered:
        if detection.end <= detection.start:
            continue
        if merged and detection.start < merged[-1].end:
            last = merged[-1]
            keep_type = last.pii_type if last.from_pattern or not detection.from_pattern else None
            merged[-1] = _Detection(
                start=last.start,
                end=max(last.end, detection.end),
                pii_type=keep_type or detection.pii_type,
                from_pattern=last.from_pattern or detection.from_pattern,
            )
        else:
            merged.append(detection)
    return [MaskedSpan(d.start, d.end, d.pii_type) for d in merged]


def _without_placeholders(masked: str) -> str:
    for pii_type in PiiType:
        masked = masked.replace(pii_type.placeholder, " ")
    return masked


def _chunks(text: str) -> Iterator[tuple[int, str]]:
    start = 0
    while start < len(text):
        end = min(start + MAX_CHUNK_CHARS, len(text))
        if end < len(text):
            newline = text.rfind("\n", start, end)
            if newline > start:
                end = newline + 1
        yield start, text[start:end]
        start = end
