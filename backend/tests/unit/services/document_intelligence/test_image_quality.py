"""UC-04 E2.2: blurred, tiny or blank scans are refused."""

from __future__ import annotations

from PIL import Image, ImageDraw, ImageEnhance

from finbot.services.document_intelligence.image_quality import assess
from tests.unit.services.document_intelligence.images import page_of, text_page


def test_a_clean_page_is_acceptable() -> None:
    assert assess([page_of(text_page())]).acceptable is True


def test_a_blurred_page_is_refused() -> None:
    verdict = assess([page_of(text_page(blur=6))])

    assert (verdict.acceptable, verdict.problem) == (False, "too_blurred")


def test_a_tiny_scan_is_refused() -> None:
    verdict = assess([page_of(text_page(size=(400, 600)))])

    assert (verdict.acceptable, verdict.problem) == (False, "resolution_too_low")


def test_a_blank_page_is_refused() -> None:
    blank = Image.new("RGB", (900, 1200), (200, 200, 200))

    verdict = assess([page_of(blank)])

    assert verdict.acceptable is False


def test_one_bad_page_fails_the_document() -> None:
    verdict = assess([page_of(text_page()), page_of(text_page(blur=6), number=2)])

    assert verdict.acceptable is False


def test_a_crisp_page_that_is_mostly_paper_is_acceptable() -> None:
    # A short invoice: a dozen lines at the top, the rest of the page blank paper.
    sparse = Image.new("RGB", (900, 1200), "white")
    draw = ImageDraw.Draw(sparse)
    for line in range(12):
        draw.text((60, 60 + 22 * line), f"Item {line}   Qty 2   Rs 1,450.00", fill="black")

    assert assess([page_of(sparse)]).acceptable is True


def test_a_washed_out_page_is_refused_as_faint() -> None:
    faint = ImageEnhance.Contrast(text_page()).enhance(0.15)

    verdict = assess([page_of(faint)])

    assert (verdict.acceptable, verdict.problem) == (False, "too_faint")
