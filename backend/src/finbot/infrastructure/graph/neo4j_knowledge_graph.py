"""IGraphQuery and IGraphWriter on Neo4j: the temporal tax-law graph (FR-LAW-03).

Per knowledge-base version (every node carries its ``kb`` id):

    (:Topic)<-[:ABOUT]-(:Provision)<-[:VERSION_OF]-(:ProvisionVersion)
    (:Provision)-[:CITES]->(:Provision)
    (:ProvisionVersion)-[:SUPERSEDES]->(:ProvisionVersion)
    (:ProvisionVersion)-[:AMENDED_BY]->(:Amendment)

Citations link provisions, not versions: section 149 cites "the salary table",
and which version of the table that means depends on the date it is read
at. So every read resolves a provision to the version in force on the
effective date, in the query itself.

Every driver failure becomes ``GraphUnavailableError``, which the retriever
turns into vector-only, degraded retrieval (UC-12 E3.4).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, LiteralString
from uuid import UUID

from neo4j import AsyncDriver, AsyncGraphDatabase, AsyncManagedTransaction
from neo4j.exceptions import DriverError, Neo4jError

from finbot.domain.models.knowledge_base import Amendment, Provision, ProvisionVersion, Topic
from finbot.interfaces.knowledge_graph import CitedVersion, GraphUnavailableError

_FAILURES = (DriverError, Neo4jError, OSError)
_IN_FORCE = "v.effective_from <= $day AND (v.effective_to IS NULL OR v.effective_to >= $day)"
_VERSION_FIELDS = "v, p.provision_id AS provision_id, a"

_INDEXES: tuple[LiteralString, ...] = (
    "CREATE INDEX kb_topic IF NOT EXISTS FOR (n:Topic) ON (n.kb, n.topic_id)",
    "CREATE INDEX kb_provision IF NOT EXISTS FOR (n:Provision) ON (n.kb, n.provision_id)",
    "CREATE INDEX kb_version IF NOT EXISTS FOR (n:ProvisionVersion) ON (n.kb, n.version_id)",
    "CREATE INDEX kb_amendment IF NOT EXISTS FOR (n:Amendment) ON (n.kb, n.amendment_id)",
)
_DROP: LiteralString = "MATCH (n {kb: $kb}) DETACH DELETE n"
_WRITE_TOPICS: LiteralString = """
UNWIND $topics AS t
CREATE (:Topic {kb: $kb, topic_id: t.topic_id, label: t.label,
                description: t.description, aliases: t.aliases})
"""
_WRITE_AMENDMENTS: LiteralString = """
UNWIND $amendments AS a
CREATE (:Amendment {kb: $kb, amendment_id: a.amendment_id, title: a.title,
                    effective_date: a.effective_date})
"""
_WRITE_PROVISIONS: LiteralString = """
UNWIND $provisions AS p
CREATE (provision:Provision {kb: $kb, provision_id: p.provision_id, heading: p.heading})
WITH provision, p
UNWIND p.topics AS topic_id
MATCH (t:Topic {kb: $kb, topic_id: topic_id})
CREATE (provision)-[:ABOUT]->(t)
"""
_WRITE_VERSIONS: LiteralString = """
UNWIND $versions AS v
MATCH (p:Provision {kb: $kb, provision_id: v.provision_id})
CREATE (version:ProvisionVersion {
    kb: $kb, version_id: v.version_id, provision_id: v.provision_id,
    source_title: v.source_title, section_ref: v.section_ref, heading: v.heading,
    effective_from: v.effective_from, effective_to: v.effective_to,
    source_url: v.source_url, text: v.text, is_excerpt: v.is_excerpt,
    supersedes: v.supersedes
})-[:VERSION_OF]->(p)
"""
_WRITE_AMENDED_BY: LiteralString = """
UNWIND $versions AS v
WITH v WHERE v.amended_by IS NOT NULL
MATCH (version:ProvisionVersion {kb: $kb, version_id: v.version_id}),
      (a:Amendment {kb: $kb, amendment_id: v.amended_by})
CREATE (version)-[:AMENDED_BY]->(a)
"""
_WRITE_SUPERSEDES: LiteralString = """
MATCH (new:ProvisionVersion {kb: $kb})
WHERE new.supersedes IS NOT NULL
MATCH (old:ProvisionVersion {kb: $kb, version_id: new.supersedes})
CREATE (new)-[:SUPERSEDES]->(old)
"""
_WRITE_CITATIONS: LiteralString = """
UNWIND $citations AS c
MATCH (from:Provision {kb: $kb, provision_id: c.from}),
      (to:Provision {kb: $kb, provision_id: c.to})
CREATE (from)-[:CITES]->(to)
"""
_COUNT: LiteralString = "MATCH (v:ProvisionVersion {kb: $kb}) RETURN count(v) AS n"
_BY_TOPIC: LiteralString = (
    "MATCH (:Topic {kb: $kb, topic_id: $topic})<-[:ABOUT]-(p:Provision {kb: $kb})"
    "<-[:VERSION_OF]-(v:ProvisionVersion) WHERE " + _IN_FORCE + " "
    "OPTIONAL MATCH (v)-[:AMENDED_BY]->(a:Amendment) "
    "RETURN " + _VERSION_FIELDS + " ORDER BY v.version_id"
)
_BY_PROVISION: LiteralString = (
    "MATCH (p:Provision {kb: $kb})<-[:VERSION_OF]-(v:ProvisionVersion) "
    "WHERE p.provision_id IN $ids AND " + _IN_FORCE + " "
    "OPTIONAL MATCH (v)-[:AMENDED_BY]->(a:Amendment) "
    "RETURN " + _VERSION_FIELDS + " ORDER BY v.version_id"
)
_CITED: LiteralString = (
    "MATCH (from:Provision {kb: $kb})-[:CITES]->(p:Provision)<-[:VERSION_OF]-(v:ProvisionVersion) "
    "WHERE from.provision_id IN $ids AND " + _IN_FORCE + " "
    "OPTIONAL MATCH (v)-[:AMENDED_BY]->(a:Amendment) "
    "RETURN from.provision_id AS cited_by, " + _VERSION_FIELDS + " "
    "ORDER BY cited_by, v.version_id"
)
_TOPICS: LiteralString = "MATCH (t:Topic {kb: $kb}) RETURN t ORDER BY t.topic_id"


class Neo4jKnowledgeGraph:
    """Reads and writes through one shared async driver."""

    def __init__(self, uri: str, user: str, password: str) -> None:
        """The driver connects lazily, on the first query."""
        self._driver: AsyncDriver = AsyncGraphDatabase.driver(uri, auth=(user, password))

    async def close(self) -> None:
        """Release the driver's connections."""
        await self._driver.close()

    async def provisions_in_force(
        self, topic: str, effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        """Versions in force on the date, of the provisions indexed under the topic."""
        rows = await self._read(_BY_TOPIC, kb=str(knowledge_base), topic=topic, day=effective_date)
        return [_to_version(row) for row in rows]

    async def versions_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        """The in-force version of each named provision."""
        if not provision_ids:
            return []
        rows = await self._read(
            _BY_PROVISION, kb=str(knowledge_base), ids=list(provision_ids), day=effective_date
        )
        return [_to_version(row) for row in rows]

    async def cited_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[CitedVersion]:
        """One hop along CITES, each target resolved to its in-force version."""
        if not provision_ids:
            return []
        rows = await self._read(
            _CITED, kb=str(knowledge_base), ids=list(provision_ids), day=effective_date
        )
        return [CitedVersion(str(row["cited_by"]), _to_version(row)) for row in rows]

    async def topics(self, *, knowledge_base: UUID) -> list[Topic]:
        """Every topic of the version."""
        rows = await self._read(_TOPICS, kb=str(knowledge_base))
        return [
            Topic(
                str(row["t"]["topic_id"]),
                str(row["t"]["label"]),
                str(row["t"]["description"]),
                tuple(str(alias) for alias in row["t"]["aliases"]),
            )
            for row in rows
        ]

    async def write(
        self, knowledge_base: UUID, topics: Sequence[Topic], provisions: Sequence[Provision]
    ) -> None:
        """Replace the version's graph in one transaction."""
        kb = str(knowledge_base)
        versions = [version for provision in provisions for version in provision.versions]
        amendments = {
            version.amended_by.amendment_id: version.amended_by
            for version in versions
            if version.amended_by is not None
        }

        async def write_all(tx: AsyncManagedTransaction) -> None:
            await tx.run(_DROP, kb=kb)
            await tx.run(_WRITE_TOPICS, kb=kb, topics=[_topic_params(t) for t in topics])
            await tx.run(
                _WRITE_AMENDMENTS,
                kb=kb,
                amendments=[_amendment_params(a) for a in amendments.values()],
            )
            await tx.run(
                _WRITE_PROVISIONS, kb=kb, provisions=[_provision_params(p) for p in provisions]
            )
            version_params = [_version_params(v) for v in versions]
            await tx.run(_WRITE_VERSIONS, kb=kb, versions=version_params)
            await tx.run(_WRITE_AMENDED_BY, kb=kb, versions=version_params)
            await tx.run(_WRITE_SUPERSEDES, kb=kb)
            await tx.run(
                _WRITE_CITATIONS,
                kb=kb,
                citations=[
                    {"from": p.provision_id, "to": cited} for p in provisions for cited in p.cites
                ],
            )

        try:
            async with self._driver.session() as session:
                for statement in _INDEXES:
                    await session.run(statement)
                await session.execute_write(write_all)
        except _FAILURES as error:
            raise GraphUnavailableError(f"could not write the graph ({error!r})") from None

    async def count(self, knowledge_base: UUID) -> int:
        """Provision versions held for the version."""
        rows = await self._read(_COUNT, kb=str(knowledge_base))
        return int(rows[0]["n"]) if rows else 0

    async def drop(self, knowledge_base: UUID) -> None:
        """Delete every node of the version."""
        try:
            async with self._driver.session() as session:
                await session.run(_DROP, kb=str(knowledge_base))
        except _FAILURES as error:
            raise GraphUnavailableError(f"could not drop the graph ({error!r})") from None

    async def _read(self, query: LiteralString, **parameters: Any) -> list[Mapping[str, Any]]:  # noqa: ANN401
        async def run(tx: AsyncManagedTransaction) -> list[Mapping[str, Any]]:
            result = await tx.run(query, **parameters)
            return [record.data() for record in [r async for r in result]]

        try:
            async with self._driver.session() as session:
                return await session.execute_read(run)
        except _FAILURES as error:
            raise GraphUnavailableError(f"graph query failed ({error!r})") from None


def _topic_params(topic: Topic) -> dict[str, Any]:
    return {
        "topic_id": topic.topic_id,
        "label": topic.label,
        "description": topic.description,
        "aliases": list(topic.aliases),
    }


def _amendment_params(amendment: Amendment) -> dict[str, Any]:
    return {
        "amendment_id": amendment.amendment_id,
        "title": amendment.title,
        "effective_date": amendment.effective_date,
    }


def _provision_params(provision: Provision) -> dict[str, Any]:
    return {
        "provision_id": provision.provision_id,
        "heading": provision.heading,
        "topics": list(provision.topics),
    }


def _version_params(version: ProvisionVersion) -> dict[str, Any]:
    return {
        "version_id": version.version_id,
        "provision_id": version.provision_id,
        "source_title": version.source_title,
        "section_ref": version.section_ref,
        "heading": version.heading,
        "effective_from": version.effective_from,
        "effective_to": version.effective_to,
        "source_url": version.source_url,
        "text": version.text,
        "is_excerpt": version.is_excerpt,
        "supersedes": version.supersedes,
        "amended_by": None if version.amended_by is None else version.amended_by.amendment_id,
    }


def _native(value: Any) -> date:  # noqa: ANN401 - a neo4j.time.Date
    return value.to_native() if hasattr(value, "to_native") else value  # type: ignore[no-any-return]


def _to_version(row: Mapping[str, Any]) -> ProvisionVersion:
    node, amendment = row["v"], row["a"]
    return ProvisionVersion(
        version_id=str(node["version_id"]),
        provision_id=str(row["provision_id"]),
        source_title=str(node["source_title"]),
        section_ref=str(node["section_ref"]),
        heading=str(node["heading"]),
        effective_from=_native(node["effective_from"]),
        effective_to=None if node.get("effective_to") is None else _native(node["effective_to"]),
        source_url=str(node["source_url"]),
        text=str(node["text"]),
        is_excerpt=bool(node["is_excerpt"]),
        supersedes=node.get("supersedes"),
        amended_by=None
        if amendment is None
        else Amendment(
            str(amendment["amendment_id"]),
            str(amendment["title"]),
            _native(amendment["effective_date"]),
        ),
    )
