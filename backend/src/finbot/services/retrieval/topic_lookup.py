"""Which topics a question names, by the words it uses (UC-12 E2.3).

When the vector index is down there is no similarity to rank by, so the
question's words are matched against each topic's aliases instead: English,
Urdu and Roman Urdu terms written into the corpus. An alias matches at the
start of a word, so "deduct" also finds "deducts" and "deduction", but
"rate" does not find "corporate". Matching ignores case.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from finbot.domain.models.knowledge_base import Topic


def detect_topics(question: str, topics: Sequence[Topic]) -> list[str]:
    """Topic ids the question mentions, most aliases matched first, then corpus order."""
    text = question.casefold()
    hits: list[tuple[int, int, str]] = []
    for order, topic in enumerate(topics):
        matched = sum(1 for alias in topic.aliases if _mentions(text, alias.casefold()))
        if matched:
            hits.append((-matched, order, topic.topic_id))
    return [topic_id for _, _, topic_id in sorted(hits)]


def _mentions(text: str, alias: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(alias)}", text) is not None
