"""Turning an uploaded PDF or image into page images.

Only PDF, JPEG and PNG are accepted (UC-04 precondition 3), and the type is
decided by the file's own signature, not by its name or the client's claim.
PDF pages are rendered at twice the PDF's nominal 72 dpi, which is the
resolution the OCR models read reliably.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt
import pypdfium2 as pdfium
from PIL import Image, UnidentifiedImageError

PDF_MIME = "application/pdf"
JPEG_MIME = "image/jpeg"
PNG_MIME = "image/png"
SUPPORTED_MIME_TYPES = frozenset({PDF_MIME, JPEG_MIME, PNG_MIME})
MAX_PAGES = 5
PDF_RENDER_SCALE = 2.0
# Decompression-bomb guard: a 10 MB PNG must not expand into gigabytes of pixels.
MAX_PIXELS_PER_PAGE = 40_000_000

_SIGNATURES = ((b"%PDF-", PDF_MIME), (b"\xff\xd8\xff", JPEG_MIME), (b"\x89PNG\r\n\x1a\n", PNG_MIME))

Pixels = npt.NDArray[np.uint8]


class UnreadableDocumentError(Exception):
    """The bytes are not a readable PDF, JPEG or PNG, or have too many pages."""


@dataclass(frozen=True, eq=False)
class PageImage:
    """One rendered page as RGB pixels (height x width x 3)."""

    number: int
    rgb: Pixels
    gray: Pixels = field(init=False)

    def __post_init__(self) -> None:
        """Derive the greyscale copy once; quality checks and scoring read it."""
        weights = np.array([0.299, 0.587, 0.114])
        object.__setattr__(self, "gray", (self.rgb @ weights).astype(np.uint8))

    @property
    def width(self) -> int:
        """Width in pixels."""
        return int(self.rgb.shape[1])

    @property
    def height(self) -> int:
        """Height in pixels."""
        return int(self.rgb.shape[0])


def detect_mime_type(data: bytes) -> str | None:
    """The supported type the bytes really are, by signature; None if unsupported."""
    return next((mime for signature, mime in _SIGNATURES if data.startswith(signature)), None)


def count_pages(data: bytes, mime_type: str) -> int:
    """How many pages the file has, without rendering them."""
    if mime_type != PDF_MIME:
        _open_image(data)
        return 1
    try:
        return len(pdfium.PdfDocument(data))
    except pdfium.PdfiumError as error:
        raise UnreadableDocumentError("not a readable PDF") from error


def render_pages(data: bytes, mime_type: str) -> tuple[PageImage, ...]:
    """Every page as pixels; ``UnreadableDocumentError`` for anything malformed."""
    if mime_type not in SUPPORTED_MIME_TYPES:
        raise UnreadableDocumentError("unsupported file type")
    if mime_type != PDF_MIME:
        return (PageImage(1, np.asarray(_open_image(data).convert("RGB"), dtype=np.uint8)),)
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as error:
        raise UnreadableDocumentError("not a readable PDF") from error
    if len(pdf) > MAX_PAGES:
        raise UnreadableDocumentError("too many pages")
    pages = []
    for index, page in enumerate(pdf, start=1):
        rendered = page.render(scale=PDF_RENDER_SCALE).to_pil().convert("RGB")
        pages.append(PageImage(index, np.asarray(rendered, dtype=np.uint8)))
    return tuple(pages)


def _open_image(data: bytes) -> Image.Image:
    try:
        image = Image.open(io.BytesIO(data))
        if image.width * image.height > MAX_PIXELS_PER_PAGE:
            raise UnreadableDocumentError("image too large")
        image.load()
    except (UnidentifiedImageError, OSError) as error:
        raise UnreadableDocumentError("not a readable image") from error
    return image
