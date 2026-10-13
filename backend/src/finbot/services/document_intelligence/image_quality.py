"""UC-04 E2.2: is a scan good enough to read?

Thresholds were calibrated on the demo fixtures (decisions log): clean scans
measure a sharpness of roughly 280-410 and the same pages blurred measure
about 2.5, so 20 separates them with a wide margin either way.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from finbot.services.document_intelligence.page_renderer import PageImage, Pixels

# A4 at roughly 85 dpi; below this, small print is unreadable for any OCR.
MIN_SHORT_SIDE_PX = 700
# Variance of the Laplacian: how much edge detail the page has.
MIN_SHARPNESS = 20.0
# Spread between dark and light pixels; a blank or washed-out page has none.
MIN_CONTRAST = 25.0


@dataclass(frozen=True, slots=True)
class QualityAssessment:
    """Whether every page passed, and the first problem found if not."""

    acceptable: bool
    problem: str | None = None


def sharpness(gray: Pixels) -> float:
    """Variance of the 4-neighbour Laplacian; low means blurred."""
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
    """Spread between the 5th and 95th percentile brightness."""
    return float(np.percentile(gray, 95) - np.percentile(gray, 5))


def assess(pages: Sequence[PageImage]) -> QualityAssessment:
    """Check resolution, sharpness and contrast of every page."""
    for page in pages:
        if min(page.width, page.height) < MIN_SHORT_SIDE_PX:
            return QualityAssessment(acceptable=False, problem="resolution_too_low")
        if sharpness(page.gray) < MIN_SHARPNESS:
            return QualityAssessment(acceptable=False, problem="too_blurred")
        if contrast(page.gray) < MIN_CONTRAST:
            return QualityAssessment(acceptable=False, problem="too_faint")
    return QualityAssessment(acceptable=True)
