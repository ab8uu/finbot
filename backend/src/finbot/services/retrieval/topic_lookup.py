from __future__ import annotations

import re
from collections.abc import Sequence

from finbot.domain.models.knowledge_base import Topic


def detect_topics(question: str, topics: Sequence[Topic]) -> list[str]:
    text = question.casefold()
    hits: list[tuple[int, int, str]] = []
    for order, topic in enumerate(topics):
        places = {start for alias in topic.aliases for start in _matches(text, alias.casefold())}
        if places:
            hits.append((-len(places), order, topic.topic_id))
    return [topic_id for _, _, topic_id in sorted(hits)]


def _matches(text: str, alias: str) -> list[int]:
    return [m.start() for m in re.finditer(rf"(?<!\w){re.escape(alias)}", text)]
