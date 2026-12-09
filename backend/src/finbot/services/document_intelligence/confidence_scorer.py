from __future__ import annotations

import numpy as np

from finbot.interfaces.ocr_engine import BoundingBox
from finbot.services.document_intelligence.page_renderer import PageImage

PAPER_PERCENTILE = 90
CLEAN_PAPER_RATIO = 0.9
ILLEGIBLE_PAPER_RATIO = 0.5


def legibility(page: PageImage, box: BoundingBox) -> float:
    top, bottom = max(int(box.top), 0), min(int(box.bottom) + 1, page.height)
    left, right = max(int(box.left), 0), min(int(box.right) + 1, page.width)
    region = page.gray[top:bottom, left:right]
    if region.size == 0:
        return 0.0
    page_paper = float(np.percentile(page.gray, PAPER_PERCENTILE))
    if page_paper == 0:
        return 0.0
    ratio = float(np.percentile(region, PAPER_PERCENTILE)) / page_paper
    scaled = (ratio - ILLEGIBLE_PAPER_RATIO) / (CLEAN_PAPER_RATIO - ILLEGIBLE_PAPER_RATIO)
    return min(1.0, max(0.0, scaled))


def score(*, recognition: float, location: float, legibility_factor: float) -> float:
    combined = recognition * location * legibility_factor
    return round(min(1.0, max(0.0, combined)), 3)
