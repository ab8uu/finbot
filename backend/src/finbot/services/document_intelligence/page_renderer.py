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
MAX_PIXELS_PER_PAGE = 40_000_000

_SIGNATURES = ((b"%PDF-", PDF_MIME), (b"\xff\xd8\xff", JPEG_MIME), (b"\x89PNG\r\n\x1a\n", PNG_MIME))

Pixels = npt.NDArray[np.uint8]


class UnreadableDocumentError(Exception): ...


@dataclass(frozen=True, eq=False)
class PageImage:
    number: int
    rgb: Pixels
    gray: Pixels = field(init=False)

    def __post_init__(self) -> None:
        weights = np.array([0.299, 0.587, 0.114])
        object.__setattr__(self, "gray", (self.rgb @ weights).astype(np.uint8))

    @property
    def width(self) -> int:
        return int(self.rgb.shape[1])

    @property
    def height(self) -> int:
        return int(self.rgb.shape[0])


def detect_mime_type(data: bytes) -> str | None:
    return next((mime for signature, mime in _SIGNATURES if data.startswith(signature)), None)


def count_pages(data: bytes, mime_type: str) -> int:
    if mime_type != PDF_MIME:
        _open_image(data)
        return 1
    try:
        return len(pdfium.PdfDocument(data))
    except pdfium.PdfiumError as error:
        raise UnreadableDocumentError("not a readable PDF") from error


def render_pages(data: bytes, mime_type: str) -> tuple[PageImage, ...]:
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
