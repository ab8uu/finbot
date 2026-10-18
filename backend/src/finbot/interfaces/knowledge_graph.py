"""Contract for the temporal tax-law graph (brief section 8, FR-LAW-03).

The graph holds, per knowledge-base version: provisions, their dated
versions, which version supersedes which and the amendment that made it,
which provisions cite which, and the topics provisions are indexed under.
This is where version-awareness lives: every read takes the effective date,
and returns only versions in force on it. A read without a date is a bug, so
the signatures do not allow one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from finbot.domain.models.knowledge_base import Provision, ProvisionVersion, Topic


class GraphUnavailableError(Exception):
    """The graph cannot be reached right now."""


@dataclass(frozen=True, slots=True)
class CitedVersion:
    """A version reached by following a citation from ``cited_by`` (a provision id)."""

    cited_by: str
    version: ProvisionVersion


class IGraphQuery(Protocol):
    """Read side, used by every retrieval."""

    async def provisions_in_force(
        self, topic: str, effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        """The versions in force on the date of every provision indexed under ``topic``."""
        ...

    async def versions_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        """The version in force on the date of each named provision that has one."""
        ...

    async def cited_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[CitedVersion]:
        """What the named provisions cite, each as the version in force on the date."""
        ...

    async def topics(self, *, knowledge_base: UUID) -> list[Topic]:
        """Every topic, with the aliases a question may use for it."""
        ...


class IGraphWriter(Protocol):
    """Write side, used only when a knowledge-base version is published."""

    async def write(
        self, knowledge_base: UUID, topics: Sequence[Topic], provisions: Sequence[Provision]
    ) -> None:
        """Replace this version's graph with the given topics and provisions."""
        ...

    async def count(self, knowledge_base: UUID) -> int:
        """Provision versions held for this knowledge-base version."""
        ...

    async def drop(self, knowledge_base: UUID) -> None:
        """Remove this version's graph."""
        ...
