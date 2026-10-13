"""Uploads become page images; anything else is refused (UC-04 E1.2)."""

from __future__ import annotations

import pytest

from finbot.services.document_intelligence.page_renderer import (
    JPEG_MIME,
    MAX_PAGES,
    PDF_MIME,
    PNG_MIME,
    UnreadableDocumentError,
    count_pages,
    detect_mime_type,
    render_pages,
)
from tests.unit.services.document_intelligence.images import encoded, pdf_with_pages, text_page


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (pdf_with_pages(1), PDF_MIME),
        (encoded(text_page(), "PNG"), PNG_MIME),
        (encoded(text_page(), "JPEG"), JPEG_MIME),
        (b"MZ\x90\x00 an executable", None),
        (b"", None),
    ],
    ids=["pdf", "png", "jpeg", "executable", "empty"],
)
def test_the_type_comes_from_the_file_signature(data: bytes, expected: str | None) -> None:
    assert detect_mime_type(data) == expected


def test_an_image_renders_as_one_page() -> None:
    (page,) = render_pages(encoded(text_page(), "PNG"), PNG_MIME)

    assert (page.number, page.width, page.height) == (1, 900, 1200)
    assert page.gray.shape == (1200, 900)


def test_a_pdf_renders_every_page_at_double_resolution() -> None:
    pages = render_pages(pdf_with_pages(2), PDF_MIME)

    assert [page.number for page in pages] == [1, 2]
    assert (pages[0].width, pages[0].height) == (1190, 1684)


def test_page_counting_does_not_render() -> None:
    assert (
        count_pages(pdf_with_pages(3), PDF_MIME),
        count_pages(encoded(text_page(), "PNG"), PNG_MIME),
    ) == (3, 1)


def test_too_many_pages_are_refused() -> None:
    with pytest.raises(UnreadableDocumentError, match="too many pages"):
        render_pages(pdf_with_pages(MAX_PAGES + 1), PDF_MIME)


@pytest.mark.parametrize(
    ("data", "mime_type"),
    [
        (b"%PDF-1.7 truncated garbage", PDF_MIME),
        (b"\x89PNG\r\n\x1a\n truncated", PNG_MIME),
        (b"plain text", "text/plain"),
    ],
    ids=["truncated-pdf", "truncated-png", "text"],
)
def test_malformed_files_are_unreadable(data: bytes, mime_type: str) -> None:
    with pytest.raises(UnreadableDocumentError):
        render_pages(data, mime_type)


@pytest.mark.parametrize("mime_type", [PDF_MIME, PNG_MIME])
def test_malformed_files_cannot_be_counted(mime_type: str) -> None:
    with pytest.raises(UnreadableDocumentError):
        count_pages(b"%PDF-1.7 garbage" if mime_type == PDF_MIME else b"\x89PNG bad", mime_type)
