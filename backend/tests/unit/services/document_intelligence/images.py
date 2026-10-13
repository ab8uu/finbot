"""Synthetic page images for the document-intelligence unit tests."""

from __future__ import annotations

import io

import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFilter

from finbot.services.document_intelligence.page_renderer import PageImage

PAGE_SIZE = (900, 1200)


def text_page(*, blur: float = 0.0, size: tuple[int, int] = PAGE_SIZE) -> Image.Image:
    """A white page with rows of dark text-like strokes, optionally blurred."""
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    for row in range(40, size[1] - 40, 40):
        for column in range(40, size[0] - 80, 60):
            draw.text((column, row), "Rs 4660", fill="black")
    return image.filter(ImageFilter.GaussianBlur(blur)) if blur else image


def encoded(image: Image.Image, image_format: str) -> bytes:
    """The image as PNG or JPEG bytes."""
    buffer = io.BytesIO()
    image.save(buffer, image_format)
    return buffer.getvalue()


def pdf_with_pages(count: int) -> bytes:
    """A blank PDF with ``count`` A4 pages."""
    document = pdfium.PdfDocument.new()
    for _ in range(count):
        document.new_page(595, 842)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def page_of(image: Image.Image, number: int = 1) -> PageImage:
    """A rendered page wrapping ``image``."""
    return PageImage(number, np.asarray(image.convert("RGB"), dtype=np.uint8))
