from __future__ import annotations

from finbot.domain.models.knowledge_base import ProvisionVersion, Topic


def version_text(version: ProvisionVersion) -> str:
    return f"{version.heading}. {version.source_title}, {version.section_ref}.\n{version.text}"


def topic_text(topic: Topic) -> str:
    return f"{topic.label}. {topic.description}"
