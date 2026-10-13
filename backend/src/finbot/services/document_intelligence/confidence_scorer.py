"""How sure FinBot is of one extracted value (FR-DOC-05).

Three independent signals are multiplied, so any one of them can pull a
field below the review threshold on its own:

* recognition - the OCR model's own score for the text;
* location    - how surely the value was tied to its label;
* legibility  - how clean the page is where the value was read.

Legibility exists because OCR scores are overconfident on damaged regions:
on the demo certificate a smudged total still reads at 1.00. A smudge or a
stain darkens the paper, so the measure compares the background brightness
of the value's region with that of the whole page. On the fixtures, clean
regions sit at about 1.0 of the page's paper brightness and the smudged
total at about 0.66.
"""

from __future__ import annotations

import numpy as np

from finbot.interfaces.ocr_engine import BoundingBox
from finbot.services.document_intelligence.page_renderer import PageImage

PAPER_PERCENTILE = 90
# Background at or above this fraction of the page's paper brightness is clean ...
CLEAN_PAPER_RATIO = 0.9
# ... and at or below this one, illegible.
ILLEGIBLE_PAPER_RATIO = 0.5


def legibility(page: PageImage, box: BoundingBox) -> float:
    """1.0 where the paper behind the value is as clean as the page's, falling to 0."""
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
    """The combined confidence in [0, 1], rounded to three places for storage."""
    combined = recognition * location * legibility_factor
    return round(min(1.0, max(0.0, combined)), 3)
