"""The OCR engine's own logic, with PaddleOCR's models replaced by fakes."""

from __future__ import annotations

import sys
from typing import Any

import numpy as np
import numpy.typing as npt
import pytest

from finbot.interfaces.ocr_engine import OcrEngineError
from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.page_renderer import PNG_MIME, UnreadableDocumentError
from tests.unit.services.document_intelligence.images import encoded, text_page

URDU_NAME = "".join(chr(code) for code in (0x0639, 0x0631, 0x06CC, 0x0628))  # "Areeb" in Urdu


def _polygon(left: int, top: int, right: int, bottom: int) -> npt.NDArray[np.int64]:
    return np.array([[left, top], [right, top], [right, bottom], [left, bottom]])


class FakeDetector:
    def __init__(self, boxes: list[tuple[int, int, int, int]]) -> None:
        self._boxes = boxes

    def predict(self, image: object) -> list[dict[str, Any]]:
        return [{"dt_polys": [_polygon(*box) for box in self._boxes]}]


class FakeRecognizer:
    """Reads crops in order from a script, recording how many crops it saw."""

    def __init__(self, readings: list[tuple[str, float]], *, fails: bool = False) -> None:
        self._readings = list(readings)
        self._fails = fails
        self.crops_seen = 0

    def predict(self, crops: list[Any], batch_size: int) -> list[dict[str, Any]]:
        if self._fails:
            raise RuntimeError("inference crashed")
        self.crops_seen += len(crops)
        taken, self._readings = self._readings[: len(crops)], self._readings[len(crops) :]
        return [{"rec_text": text, "rec_score": score} for text, score in taken]


def _engine(detector: FakeDetector, latin: FakeRecognizer, urdu: FakeRecognizer) -> PaddleOcrEngine:
    engine = PaddleOcrEngine()
    engine._loaded = (detector, latin, urdu)
    return engine


PNG = encoded(text_page(), "PNG")


async def test_lines_come_back_top_to_bottom_with_their_boxes() -> None:
    detector = FakeDetector([(10, 300, 200, 330), (10, 100, 200, 130)])
    urdu = FakeRecognizer([("", 0.1), ("", 0.1)])
    latin = FakeRecognizer([("Employee Name", 0.99), ("Total", 0.98)])

    result = await _engine(detector, latin, urdu).recognize(PNG, PNG_MIME)

    (page,) = result.pages
    assert [line.text for line in page.lines] == ["Employee Name", "Total"]
    assert (page.lines[0].box.top, page.lines[1].box.top) == (100, 300)


async def test_urdu_lines_keep_the_urdu_reading_and_skip_the_latin_model() -> None:
    detector = FakeDetector([(10, 100, 200, 130), (10, 200, 200, 230)])
    urdu = FakeRecognizer([(URDU_NAME, 0.93), ("3,600,00", 0.9)])
    latin = FakeRecognizer([("3,600,000", 1.0)])

    result = await _engine(detector, latin, urdu).recognize(PNG, PNG_MIME)

    assert [(line.text, line.confidence) for line in result.pages[0].lines] == [
        (URDU_NAME, 0.93),
        ("3,600,000", 1.0),
    ]
    assert latin.crops_seen == 1


async def test_lines_with_no_text_are_dropped() -> None:
    detector = FakeDetector([(10, 100, 200, 130)])

    result = await _engine(
        detector, FakeRecognizer([("  ", 0.2)]), FakeRecognizer([("", 0.1)])
    ).recognize(PNG, PNG_MIME)

    assert result.pages[0].lines == ()


async def test_the_whole_text_joins_lines_in_order() -> None:
    detector = FakeDetector([(10, 100, 200, 130), (10, 200, 200, 230)])
    latin = FakeRecognizer([("CNIC", 1.0), ("03520-7718492-5", 1.0)])

    result = await _engine(detector, latin, FakeRecognizer([("", 0), ("", 0)])).recognize(
        PNG, PNG_MIME
    )

    assert result.text == "CNIC\n03520-7718492-5"


async def test_a_model_failure_becomes_a_retryable_ocr_error() -> None:
    engine = _engine(
        FakeDetector([(10, 10, 50, 50)]), FakeRecognizer([]), FakeRecognizer([], fails=True)
    )

    with pytest.raises(OcrEngineError) as raised:
        await engine.recognize(PNG, PNG_MIME)

    assert raised.value.__cause__ is None


async def test_an_unreadable_file_is_not_an_ocr_failure() -> None:
    engine = _engine(FakeDetector([]), FakeRecognizer([]), FakeRecognizer([]))

    with pytest.raises(UnreadableDocumentError):
        await engine.recognize(b"\x89PNG\r\n\x1a\nbroken", PNG_MIME)


class _FakePaddle:
    """Stands in for the paddleocr module: models whose behaviour depends on oneDNN."""

    def __init__(self, *, fails_with_onednn: bool, fails_without: bool = False) -> None:
        self.loads: list[bool] = []
        outer = self

        class TextDetection:
            def __init__(self, model_name: str, enable_mkldnn: bool) -> None:
                outer.loads.append(enable_mkldnn)
                self._broken = (enable_mkldnn and fails_with_onednn) or (
                    not enable_mkldnn and fails_without
                )

            def predict(self, image: object) -> list[dict[str, Any]]:
                if self._broken:
                    raise RuntimeError("(Unimplemented) kernel not supported on this CPU")
                return [{"dt_polys": [_polygon(10, 100, 200, 130)]}]

        class TextRecognition:
            def __init__(self, model_name: str, enable_mkldnn: bool) -> None:
                pass

            def predict(self, crops: list[Any], batch_size: int) -> list[dict[str, Any]]:
                return [{"rec_text": "Total", "rec_score": 0.99} for _ in crops]

        self.TextDetection = TextDetection
        self.TextRecognition = TextRecognition


async def test_a_cpu_without_onednn_support_falls_back_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    paddle = _FakePaddle(fails_with_onednn=True)
    monkeypatch.setitem(sys.modules, "paddleocr", paddle)
    engine = PaddleOcrEngine()

    first = await engine.recognize(PNG, PNG_MIME)
    second = await engine.recognize(PNG, PNG_MIME)

    assert [line.text for line in first.pages[0].lines] == ["Total"]
    assert second == first
    assert paddle.loads == [True, False]


async def test_a_failure_without_onednn_is_an_ocr_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(
        sys.modules, "paddleocr", _FakePaddle(fails_with_onednn=True, fails_without=True)
    )

    with pytest.raises(OcrEngineError):
        await PaddleOcrEngine().recognize(PNG, PNG_MIME)
