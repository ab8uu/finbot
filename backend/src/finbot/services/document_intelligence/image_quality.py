from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from finbot.services.document_intelligence.page_renderer import PageImage, Pixels

MIN_SHORT_SIDE_PX = 700
MIN_SHARPNESS = 20.0
MIN_CONTRAST = 50.0
INK_PERCENTILE = 0.1


@dataclass(frozen=True, slots=True)
class QualityAssessment:
    acceptable: bool
    problem: str | None = None


def sharpness(gray: Pixels) -> float:
    pixels = gray.astype(np.float64)
    laplacian = (
        pixels[:-2, 1:-1]
        + pixels[2:, 1:-1]
        + pixels[1:-1, :-2]
        + pixels[1:-1, 2:]
        - 4 * pixels[1:-1, 1:-1]
    )
    return float(laplacian.var())


def contrast(gray: Pixels) -> float:
    return float(np.percentile(gray, 50) - np.percentile(gray, INK_PERCENTILE))


def assess(pages: Sequence[PageImage]) -> QualityAssessment:
    for page in pages:
        if min(page.width, page.height) < MIN_SHORT_SIDE_PX:
            return QualityAssessment(acceptable=False, problem="resolution_too_low")
        if sharpness(page.gray) < MIN_SHARPNESS:
            return QualityAssessment(acceptable=False, problem="too_blurred")
        if contrast(page.gray) < MIN_CONTRAST:
            return QualityAssessment(acceptable=False, problem="too_faint")
    return QualityAssessment(acceptable=True)
