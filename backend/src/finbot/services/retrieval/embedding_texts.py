"""The text embedded for each provision version and topic.

A provision's heading and section reference go in front of its text: a
question names "the salary table" or "section 149" far more often than it
repeats the Ordinance's wording, and the heading is what says what a
provision is about. A topic is embedded as its label and description, which
carry the same theme in English, Urdu and Roman Urdu.
"""

from __future__ import annotations

from finbot.domain.models.knowledge_base import ProvisionVersion, Topic


def version_text(version: ProvisionVersion) -> str:
    """Heading, citation and text of one version."""
    return f"{version.heading}. {version.source_title}, {version.section_ref}.\n{version.text}"


def topic_text(topic: Topic) -> str:
    """Label and description of one topic."""
    return f"{topic.label}. {topic.description}"
