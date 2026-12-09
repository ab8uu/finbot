from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class OcrEngineError(Exception): ...


@dataclass(frozen=True, slots=True)
class BoundingBox:
    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2

    @property
    def center_y(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass(frozen=True, slots=True)
class OcrLine:
    text: str
    confidence: float
    box: BoundingBox


@dataclass(frozen=True, slots=True)
class OcrPage:
    number: int
    width: int
    height: int
    lines: tuple[OcrLine, ...]


@dataclass(frozen=True, slots=True)
class OcrResult:
    pages: tuple[OcrPage, ...]

    @property
    def text(self) -> str:
        return "\n".join(line.text for page in self.pages for line in page.lines)


class IOcrEngine(Protocol):
    async def recognize(self, file: bytes, mime_type: str) -> OcrResult: ...
