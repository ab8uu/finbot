"""Knowledge-base versions and the evidence retrieved from them (SRS 3.2.4, Fig 4.14).

``knowledge_base_versions`` is the class diagram's KnowledgeBaseVersion; the
ER diagram has no table for it, and UC-12 needs one to know which version is
active (pre-condition 1, E4.1). A partial unique index allows one ACTIVE row.

``retrieved_evidence`` keeps each provision version that was returned, with
its text, so a later audit can read exactly what an answer or calculation
was grounded in even after a newer knowledge base replaces this one. Rows
are never deleted while their knowledge-base version exists.
"""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from finbot.domain.enums import KnowledgeBaseStatus
from finbot.infrastructure.database.base import Base, CreatedAtMixin, TimestampsMixin

LABEL_MAX_LENGTH = 200
DIGEST_LENGTH = 64
EMBEDDING_MODEL_MAX_LENGTH = 200
VERSION_ID_MAX_LENGTH = 100
SOURCE_TITLE_MAX_LENGTH = 200
SECTION_REF_MAX_LENGTH = 300
SOURCE_URL_MAX_LENGTH = 500

knowledge_base_status_enum = Enum(
    KnowledgeBaseStatus,
    name="knowledge_base_status",
    values_callable=lambda members: [m.value for m in members],
)


class KnowledgeBaseVersion(TimestampsMixin, Base):
    """One published snapshot of the corpus."""

    __tablename__ = "knowledge_base_versions"
    __table_args__ = (
        CheckConstraint("coverage_start <= coverage_end", name="coverage_in_order"),
        CheckConstraint("provision_count >= 0", name="provision_count_non_negative"),
        CheckConstraint(
            "(status = 'DRAFT') = (published_at IS NULL AND effective_date IS NULL)",
            name="published_unless_draft",
        ),
        Index(
            "uq_knowledge_base_versions_one_active",
            "status",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        Index("ix_knowledge_base_versions_corpus_digest", "corpus_digest"),
    )

    version_id: Mapped[UUID] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(LABEL_MAX_LENGTH), nullable=False)
    status: Mapped[KnowledgeBaseStatus] = mapped_column(knowledge_base_status_enum, nullable=False)
    coverage_start: Mapped[date] = mapped_column(Date, nullable=False)
    coverage_end: Mapped[date] = mapped_column(Date, nullable=False)
    corpus_digest: Mapped[str] = mapped_column(String(DIGEST_LENGTH), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(EMBEDDING_MODEL_MAX_LENGTH), nullable=False)
    provision_count: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_date: Mapped[date | None] = mapped_column(Date)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RetrievedEvidence(CreatedAtMixin, Base):
    """A provision version as returned by UC-12, with the text it held."""

    __tablename__ = "retrieved_evidence"
    __table_args__ = (
        UniqueConstraint(
            "knowledge_base_version_id",
            "provision_version_id",
            name="uq_retrieved_evidence_version_provision",
        ),
    )

    evidence_id: Mapped[UUID] = mapped_column(primary_key=True)
    knowledge_base_version_id: Mapped[UUID] = mapped_column(
        # Named here: the convention's name would pass PostgreSQL's 63-character limit.
        ForeignKey(
            "knowledge_base_versions.version_id",
            ondelete="RESTRICT",
            name="fk_retrieved_evidence_knowledge_base_version",
        ),
        nullable=False,
    )
    provision_version_id: Mapped[str] = mapped_column(String(VERSION_ID_MAX_LENGTH), nullable=False)
    source_title: Mapped[str] = mapped_column(String(SOURCE_TITLE_MAX_LENGTH), nullable=False)
    section_ref: Mapped[str] = mapped_column(String(SECTION_REF_MAX_LENGTH), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    source_url: Mapped[str] = mapped_column(String(SOURCE_URL_MAX_LENGTH), nullable=False)
    snippet: Mapped[str] = mapped_column(Text, nullable=False)
