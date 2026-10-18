"""IVectorQuery and IVectorIndexWriter on Qdrant (brief section 8).

One collection per knowledge-base version, so publishing a new version never
disturbs the one being read, and evidence stays traceable to the exact
index it came from. Each provision version is a point whose payload holds
everything needed to cite it - including its in-force dates, stored as day
numbers so Qdrant can filter on them. That payload is what lets retrieval
still return version-correct provisions when the graph is down (UC-12 E3.4).

Cosine distance: Qdrant normalises the vectors, so a score is the cosine
similarity. Every client or server failure becomes
``VectorIndexUnavailableError``, which the retriever turns into a degraded
retrieval rather than an error (UC-12 E2.3).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any
from uuid import UUID, uuid5

import httpx
from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from finbot.domain.models.knowledge_base import Amendment, ProvisionVersion, Topic
from finbot.interfaces.embedding_service import Vector
from finbot.interfaces.vector_index import EvidenceChunk, TopicMatch, VectorIndexUnavailableError

COLLECTION_PREFIX = "finbot_kb_"
POINT_NAMESPACE = UUID("2c8e7f0a-4b6d-4e3a-9c1f-7d5b8a2e6f10")
PROVISION = "provision"
TOPIC = "topic"
# An open-ended version is stored as ending on the last representable day.
OPEN_END = date.max.toordinal()
UPSERT_BATCH = 64
DEFAULT_TIMEOUT_SECONDS = 10
_FAILURES = (UnexpectedResponse, ResponseHandlingException, httpx.HTTPError, OSError, ValueError)


def collection_name(knowledge_base: UUID) -> str:
    """The collection holding one knowledge-base version."""
    return f"{COLLECTION_PREFIX}{knowledge_base.hex}"


class QdrantVectorIndex:
    """Reads and writes through one shared async client."""

    def __init__(self, url: str, *, timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS) -> None:
        """No connection is made until the first call."""
        # The server release is pinned to the client's in compose and CI. The client's own
        # version probe would warn on every start while Qdrant is down, which is a state
        # retrieval handles (UC-12 E2.3), not a misconfiguration.
        self._client = AsyncQdrantClient(
            url=url, timeout=timeout_seconds, check_compatibility=False
        )

    async def close(self) -> None:
        """Release the client's connections."""
        await self._client.close()

    async def search(
        self,
        vector: Vector,
        *,
        top_k: int,
        effective_date: date | None,
        knowledge_base: UUID,
    ) -> list[EvidenceChunk]:
        """Closest provision versions, limited to those in force on the date when one is given."""
        conditions = [_kind(PROVISION)]
        if effective_date is not None:
            day = effective_date.toordinal()
            conditions += [
                models.FieldCondition(key="effective_from", range=models.Range(lte=day)),
                models.FieldCondition(key="effective_to", range=models.Range(gte=day)),
            ]
        points = await self._query(knowledge_base, vector, conditions, top_k)
        return [EvidenceChunk(_to_version(point.payload or {}), point.score) for point in points]

    async def search_topics(
        self, vector: Vector, *, top_k: int, knowledge_base: UUID
    ) -> list[TopicMatch]:
        """Closest topics."""
        points = await self._query(knowledge_base, vector, [_kind(TOPIC)], top_k)
        return [TopicMatch(str((point.payload or {})["topic_id"]), point.score) for point in points]

    async def similarities(
        self, vector: Vector, version_ids: Sequence[str], *, knowledge_base: UUID
    ) -> dict[str, float]:
        """Scores for the named versions only."""
        if not version_ids:
            return {}
        condition = models.FieldCondition(
            key="version_id", match=models.MatchAny(any=list(version_ids))
        )
        points = await self._query(
            knowledge_base, vector, [_kind(PROVISION), condition], len(version_ids)
        )
        return {str((point.payload or {})["version_id"]): point.score for point in points}

    async def create(self, knowledge_base: UUID, dimension: int) -> None:
        """A fresh collection, with payload indexes for the filters retrieval uses."""
        name = collection_name(knowledge_base)
        try:
            if await self._client.collection_exists(name):
                await self._client.delete_collection(name)
            await self._client.create_collection(
                name,
                vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
            )
            for field, schema in (
                ("kind", models.PayloadSchemaType.KEYWORD),
                ("version_id", models.PayloadSchemaType.KEYWORD),
                ("effective_from", models.PayloadSchemaType.INTEGER),
                ("effective_to", models.PayloadSchemaType.INTEGER),
            ):
                await self._client.create_payload_index(name, field, field_schema=schema)
        except _FAILURES as error:
            raise VectorIndexUnavailableError(f"could not create index ({error!r})") from None

    async def add_versions(
        self, knowledge_base: UUID, entries: Sequence[tuple[ProvisionVersion, Vector]]
    ) -> None:
        """Upsert one point per version; its id is derived from the version id."""
        points = [
            models.PointStruct(
                id=str(uuid5(POINT_NAMESPACE, f"{PROVISION}:{version.version_id}")),
                vector=list(vector),
                payload=_version_payload(version),
            )
            for version, vector in entries
        ]
        await self._upsert(knowledge_base, points)

    async def add_topics(
        self, knowledge_base: UUID, entries: Sequence[tuple[Topic, Vector]]
    ) -> None:
        """Upsert one point per topic."""
        points = [
            models.PointStruct(
                id=str(uuid5(POINT_NAMESPACE, f"{TOPIC}:{topic.topic_id}")),
                vector=list(vector),
                payload={"kind": TOPIC, "topic_id": topic.topic_id, "label": topic.label},
            )
            for topic, vector in entries
        ]
        await self._upsert(knowledge_base, points)

    async def count(self, knowledge_base: UUID) -> int:
        """Points in the version's collection, 0 when there is none."""
        name = collection_name(knowledge_base)
        try:
            if not await self._client.collection_exists(name):
                return 0
            return (await self._client.count(name, exact=True)).count
        except _FAILURES as error:
            raise VectorIndexUnavailableError(f"could not count ({error!r})") from None

    async def drop(self, knowledge_base: UUID) -> None:
        """Delete the version's collection if it exists."""
        name = collection_name(knowledge_base)
        try:
            if await self._client.collection_exists(name):
                await self._client.delete_collection(name)
        except _FAILURES as error:
            raise VectorIndexUnavailableError(f"could not drop index ({error!r})") from None

    async def _query(
        self,
        knowledge_base: UUID,
        vector: Vector,
        conditions: list[models.FieldCondition],
        limit: int,
    ) -> list[models.ScoredPoint]:
        try:
            response = await self._client.query_points(
                collection_name(knowledge_base),
                query=list(vector),
                query_filter=models.Filter(must=list(conditions)),
                limit=limit,
                with_payload=True,
            )
        except _FAILURES as error:
            raise VectorIndexUnavailableError(f"search failed ({error!r})") from None
        return list(response.points)

    async def _upsert(self, knowledge_base: UUID, points: list[models.PointStruct]) -> None:
        name = collection_name(knowledge_base)
        try:
            for start in range(0, len(points), UPSERT_BATCH):
                await self._client.upsert(
                    name, points=points[start : start + UPSERT_BATCH], wait=True
                )
        except _FAILURES as error:
            raise VectorIndexUnavailableError(f"could not write index ({error!r})") from None


def _kind(kind: str) -> models.FieldCondition:
    return models.FieldCondition(key="kind", match=models.MatchValue(value=kind))


def _version_payload(version: ProvisionVersion) -> dict[str, Any]:
    amendment = version.amended_by
    return {
        "kind": PROVISION,
        "version_id": version.version_id,
        "provision_id": version.provision_id,
        "source_title": version.source_title,
        "section_ref": version.section_ref,
        "heading": version.heading,
        "effective_from": version.effective_from.toordinal(),
        "effective_to": OPEN_END
        if version.effective_to is None
        else version.effective_to.toordinal(),
        "source_url": version.source_url,
        "text": version.text,
        "is_excerpt": version.is_excerpt,
        "supersedes": version.supersedes,
        "amended_by": None
        if amendment is None
        else {
            "amendment_id": amendment.amendment_id,
            "title": amendment.title,
            "effective_date": amendment.effective_date.isoformat(),
        },
    }


def _to_version(payload: dict[str, Any]) -> ProvisionVersion:
    amendment = payload.get("amended_by")
    effective_to = int(payload["effective_to"])
    return ProvisionVersion(
        version_id=str(payload["version_id"]),
        provision_id=str(payload["provision_id"]),
        source_title=str(payload["source_title"]),
        section_ref=str(payload["section_ref"]),
        heading=str(payload["heading"]),
        effective_from=date.fromordinal(int(payload["effective_from"])),
        effective_to=None if effective_to == OPEN_END else date.fromordinal(effective_to),
        source_url=str(payload["source_url"]),
        text=str(payload["text"]),
        is_excerpt=bool(payload["is_excerpt"]),
        supersedes=payload.get("supersedes"),
        amended_by=None
        if amendment is None
        else Amendment(
            str(amendment["amendment_id"]),
            str(amendment["title"]),
            date.fromisoformat(str(amendment["effective_date"])),
        ),
    )
