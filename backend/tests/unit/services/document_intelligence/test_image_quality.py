"""UC-04 E2.2: blurred, tiny or blank scans are refused."""

from __future__ import annotations

from PIL import Image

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
