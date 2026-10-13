"""Field confidence: recognition x location x legibility (FR-DOC-05)."""

from __future__ import annotations

from PIL import ImageDraw

from finbot.interfaces.ocr_engine import BoundingBox
from finbot.services.document_intelligence.confidence_scorer import legibility, score
from tests.unit.services.document_intelligence.images import page_of, text_page

CLEAN = BoundingBox(left=100, top=100, right=300, bottom=130)
SMUDGED = BoundingBox(left=100, top=600, right=300, bottom=630)


def _page_with_smudge(darkness: int) -> object:
    image = text_page()
    ImageDraw.Draw(image).rectangle((80, 580, 320, 650), fill=(darkness, darkness, darkness))
    return page_of(image)


def test_clean_paper_is_fully_legible() -> None:
    assert legibility(page_of(text_page()), CLEAN) == 1.0


def test_a_darkened_region_is_less_legible() -> None:
    page = _page_with_smudge(160)

    assert 0.0 < legibility(page, SMUDGED) < 0.6  # type: ignore[arg-type]


def test_a_black_region_is_illegible() -> None:
    assert legibility(_page_with_smudge(0), SMUDGED) == 0.0  # type: ignore[arg-type]


def test_a_box_outside_the_page_is_illegible() -> None:
    outside = BoundingBox(left=5000, top=5000, right=5100, bottom=5050)

    assert legibility(page_of(text_page()), outside) == 0.0


def test_the_signals_multiply() -> None:
    assert score(recognition=1.0, location=0.9, legibility_factor=0.5) == 0.45


def test_a_perfect_read_of_a_smudged_value_falls_below_review() -> None:
    assert score(recognition=1.0, location=1.0, legibility_factor=0.4) < 0.85
