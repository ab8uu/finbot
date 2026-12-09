from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from finbot.domain.models.knowledge_base import Provision, ProvisionVersion, Topic


class GraphUnavailableError(Exception): ...


@dataclass(frozen=True, slots=True)
class CitedVersion:
    cited_by: str
    version: ProvisionVersion


class IGraphQuery(Protocol):
    async def provisions_in_force(
        self, topic: str, effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]: ...

    async def versions_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]: ...

    async def cited_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[CitedVersion]: ...

    async def topics(self, *, knowledge_base: UUID) -> list[Topic]: ...


class IGraphWriter(Protocol):
    async def write(
        self, knowledge_base: UUID, topics: Sequence[Topic], provisions: Sequence[Provision]
    ) -> None: ...

    async def count(self, knowledge_base: UUID) -> int: ...

    async def drop(self, knowledge_base: UUID) -> None: ...
