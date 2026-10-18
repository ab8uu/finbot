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
        # Count places in the question, not aliases: "tankhwa" and "tankhwah" both
        # match one word once.
        places = {start for alias in topic.aliases for start in _matches(text, alias.casefold())}
        if places:
            hits.append((-len(places), order, topic.topic_id))
    return [topic_id for _, _, topic_id in sorted(hits)]


def _matches(text: str, alias: str) -> list[int]:
    return [m.start() for m in re.finditer(rf"(?<!\w){re.escape(alias)}", text)]
