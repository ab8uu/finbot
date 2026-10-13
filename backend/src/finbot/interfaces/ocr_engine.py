"""Contract for local OCR and layout analysis (brief section 8, UC-04 step 4).

OCR runs in our own process, before masking: a scanned document has no text
to mask until it has been read, and nothing has left the platform yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class OcrEngineError(Exception):
    """OCR could not run (model failed to load, inference error). Worth retrying."""


@dataclass(frozen=True, slots=True)
class BoundingBox:
    """An axis-aligned box in page pixels; origin top-left."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        """Horizontal extent."""
        return self.right - self.left

    @property
    def height(self) -> float:
        """Vertical extent."""
        return self.bottom - self.top

    @property
    def center_x(self) -> float:
        """Horizontal midpoint."""
        return (self.left + self.right) / 2

    @property
    def center_y(self) -> float:
        """Vertical midpoint."""
        return (self.top + self.bottom) / 2


@dataclass(frozen=True, slots=True)
class OcrLine:
    """One detected line of text and how sure the recogniser is of it (0..1)."""

    text: str
    confidence: float
    box: BoundingBox


@dataclass(frozen=True, slots=True)
class OcrPage:
    """The lines of one page, top to bottom, with the page size they refer to."""

    number: int
    width: int
    height: int
    lines: tuple[OcrLine, ...]


@dataclass(frozen=True, slots=True)
class OcrResult:
    """Every page of a document."""

    pages: tuple[OcrPage, ...]

    @property
    def text(self) -> str:
        """All recognised text, one line per line, pages in order."""
        return "\n".join(line.text for page in self.pages for line in page.lines)


class IOcrEngine(Protocol):
    """Reads text and layout from a PDF or image."""

    async def recognize(self, file: bytes, mime_type: str) -> OcrResult:
        """Recognise every page, or raise ``OcrEngineError``."""
        ...
