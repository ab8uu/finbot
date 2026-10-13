"""IOcrEngine with PaddleOCR, run locally in-process (SRS Table 3.13).

Detection runs once per page. Each detected line is then read by two
recognisers: the Arabic-script model, which covers Urdu, and the Latin
model, which is more accurate on English, Roman Urdu, identifiers and
amounts. A document's language is never asked for, because Pakistani
certificates mix scripts on one page. To save time the Urdu model reads
every line first, and the slower Latin model reads only the lines in which
it found no Arabic script.

PaddleOCR is imported on first use, not at import time, so the API process
(which never runs OCR) does not load it.
"""

from __future__ import annotations

import asyncio
import os
import re
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import structlog

from finbot.interfaces.ocr_engine import BoundingBox, OcrEngineError, OcrLine, OcrPage, OcrResult
from finbot.services.document_intelligence.page_renderer import (
    PageImage,
    Pixels,
    render_pages,
)

DEFAULT_DETECTION_MODEL = "PP-OCRv6_medium_det"
DEFAULT_LATIN_MODEL = "PP-OCRv6_medium_rec"
DEFAULT_URDU_MODEL = "arabic_PP-OCRv5_mobile_rec"
RECOGNITION_BATCH = 16
CROP_PADDING_PX = 2
# Arabic, Arabic Supplement and the Arabic presentation-form blocks.
_logger = structlog.get_logger(__name__)
_ARABIC_SCRIPT = re.compile(r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")


@dataclass(frozen=True, slots=True)
class OcrModels:
    """Which PaddleOCR models to load; names are PaddleX model identifiers."""

    detection: str = DEFAULT_DETECTION_MODEL
    latin: str = DEFAULT_LATIN_MODEL
    urdu: str = DEFAULT_URDU_MODEL


@dataclass(frozen=True, slots=True)
class _Reading:
    text: str
    confidence: float


class PaddleOcrEngine:
    """Thread-safe: models load once, and inference is serialised behind a lock."""

    def __init__(self, models: OcrModels | None = None) -> None:
        """Nothing loads until the first document arrives."""
        self._models = models or OcrModels()
        self._lock = threading.Lock()
        self._loaded: tuple[Any, Any, Any] | None = None
        self._use_onednn = True

    def warm_up(self) -> None:
        """Load every model now rather than on the first document."""
        with self._lock:
            self._load()

    async def recognize(self, file: bytes, mime_type: str) -> OcrResult:
        """Render and read every page off the event loop."""
        return await asyncio.to_thread(self._recognize, file, mime_type)

    def _recognize(self, file: bytes, mime_type: str) -> OcrResult:
        pages = render_pages(file, mime_type)
        with self._lock:
            try:
                return self._read_pages(pages)
            except Exception as error:  # noqa: BLE001 - any model failure is an OCR failure
                _log_failure(error, onednn=self._use_onednn)
                if not self._use_onednn:
                    raise OcrEngineError(f"OCR failed ({type(error).__name__})") from None
            # oneDNN speeds CPU inference ~5x but not every CPU supports every kernel;
            # rebuild the models without it once and stay on that path from then on.
            self._use_onednn = False
            self._loaded = None
            try:
                return self._read_pages(pages)
            except Exception as error:  # noqa: BLE001 - any model failure is an OCR failure
                _log_failure(error, onednn=False)
                raise OcrEngineError(f"OCR failed ({type(error).__name__})") from None

    def _read_pages(self, pages: Sequence[PageImage]) -> OcrResult:
        detector, latin, urdu = self._load()
        return OcrResult(tuple(self._read(page, detector, latin, urdu) for page in pages))

    def _load(self) -> tuple[Any, Any, Any]:
        if self._loaded is None:
            # Model files come from the local cache; skip PaddleX's network probe.
            os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
            from paddleocr import TextDetection, TextRecognition  # noqa: PLC0415

            onednn = self._use_onednn
            self._loaded = (
                TextDetection(model_name=self._models.detection, enable_mkldnn=onednn),
                TextRecognition(model_name=self._models.latin, enable_mkldnn=onednn),
                TextRecognition(model_name=self._models.urdu, enable_mkldnn=onednn),
            )
        return self._loaded

    def _read(self, page: PageImage, detector: Any, latin: Any, urdu: Any) -> OcrPage:  # noqa: ANN401
        (detected,) = list(detector.predict(page.rgb))
        boxes = sorted(
            (_box_of(polygon) for polygon in detected["dt_polys"]),
            key=lambda box: (box.top, box.left),
        )
        crops = [_crop(page.rgb, box) for box in boxes]
        readings = _recognise(urdu, crops)
        latin_indexes = [i for i, r in enumerate(readings) if not _ARABIC_SCRIPT.search(r.text)]
        for index, reading in zip(
            latin_indexes, _recognise(latin, [crops[i] for i in latin_indexes]), strict=True
        ):
            if reading.text.strip():  # the Latin model reads non-Arabic lines better
                readings[index] = reading
        lines = tuple(
            OcrLine(text=reading.text.strip(), confidence=reading.confidence, box=box)
            for box, reading in zip(boxes, readings, strict=True)
            if reading.text.strip()
        )
        return OcrPage(number=page.number, width=page.width, height=page.height, lines=lines)


def _log_failure(error: Exception, *, onednn: bool) -> None:
    """The library's own message is about tensors and kernels, never document text."""
    _logger.warning(
        "ocr_inference_failed",
        error_type=type(error).__name__,
        detail=str(error).splitlines()[0][:300] if str(error) else "",
        onednn=onednn,
    )


def _box_of(polygon: Any) -> BoundingBox:  # noqa: ANN401 - a numpy array from PaddleOCR
    xs = [float(point[0]) for point in polygon]
    ys = [float(point[1]) for point in polygon]
    return BoundingBox(left=min(xs), top=min(ys), right=max(xs), bottom=max(ys))


def _crop(rgb: Pixels, box: BoundingBox) -> Pixels:
    top = max(int(box.top) - CROP_PADDING_PX, 0)
    left = max(int(box.left) - CROP_PADDING_PX, 0)
    bottom = min(int(box.bottom) + CROP_PADDING_PX + 1, rgb.shape[0])
    right = min(int(box.right) + CROP_PADDING_PX + 1, rgb.shape[1])
    return rgb[top:bottom, left:right]


def _recognise(model: Any, crops: Sequence[Pixels]) -> list[_Reading]:  # noqa: ANN401
    if not crops:
        return []
    return [
        _Reading(text=str(result["rec_text"]), confidence=float(result["rec_score"]))
        for result in model.predict(list(crops), batch_size=RECOGNITION_BATCH)
    ]
