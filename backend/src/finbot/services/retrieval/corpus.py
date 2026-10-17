"""The curated corpus file, read and checked before anything is indexed.

A knowledge-base version is only as trustworthy as the corpus it was built
from, so every rule the retrieval relies on is checked here, once, and a
corpus that breaks one is refused rather than published:

* ids are unique, and every topic, citation, source and amendment named exists;
* the versions of one provision are in date order, never overlap, and a
  version that supersedes another starts the day after it ends - so exactly
  one version is in force on any date;
* every version lies inside the coverage period and is verified in the
  edition it is cited from.

The digest is the SHA-256 of the file's bytes: the same file always yields
the same knowledge-base version, and a changed file yields a new one.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from finbot.domain.models.knowledge_base import Amendment, ProvisionVersion, Topic


class CorpusError(ValueError):
    """The corpus breaks a rule retrieval depends on; it must not be published."""


@dataclass(frozen=True, slots=True)
class CorpusProvision:
    """A provision, the topics it is indexed under and the provisions it cites."""

    provision_id: str
    heading: str
    topics: tuple[str, ...]
    cites: tuple[str, ...]
    versions: tuple[ProvisionVersion, ...]


@dataclass(frozen=True, slots=True)
class Corpus:
    """Everything one knowledge-base version is built from."""

    corpus_id: str
    label: str
    digest: str
    coverage_start: date
    coverage_end: date
    topics: tuple[Topic, ...]
    provisions: tuple[CorpusProvision, ...]

    @property
    def versions(self) -> tuple[ProvisionVersion, ...]:
        """Every provision version, in corpus order."""
        return tuple(version for provision in self.provisions for version in provision.versions)


def load_corpus(raw: bytes) -> Corpus:
    """Parse and check the corpus file's bytes."""
    try:
        corpus = _parse(json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest())
    except CorpusError:
        raise
    except (KeyError, TypeError, ValueError) as error:  # JSON and date errors are ValueErrors
        raise CorpusError(f"corpus file is malformed: {error!r}") from error
    _check(corpus)
    return corpus


def _parse(data: Mapping[str, Any], digest: str) -> Corpus:
    sources = data["sources"]
    amendments = {
        item["amendment_id"]: Amendment(
            item["amendment_id"], item["title"], date.fromisoformat(item["effective_date"])
        )
        for item in data["amendments"]
    }
    topics = tuple(
        Topic(item["topic_id"], item["label"], item["description"], tuple(item["aliases"]))
        for item in data["topics"]
    )
    provisions = tuple(_provision(item, sources, amendments) for item in data["provisions"])
    return Corpus(
        corpus_id=data["corpus_id"],
        label=data["label"],
        digest=digest,
        coverage_start=date.fromisoformat(data["coverage"]["start"]),
        coverage_end=date.fromisoformat(data["coverage"]["end"]),
        topics=topics,
        provisions=provisions,
    )


def _provision(
    item: Mapping[str, Any], sources: Mapping[str, Any], amendments: Mapping[str, Amendment]
) -> CorpusProvision:
    versions = []
    for version in item["versions"]:
        source_key = version["source_key"]
        if source_key not in sources:
            raise CorpusError(f"{version['version_id']}: unknown source {source_key!r}")
        if source_key not in version["verified_in"] or not set(version["verified_in"]) <= set(
            sources
        ):
            raise CorpusError(f"{version['version_id']}: not verified in its own source")
        amended_by = version.get("amended_by")
        if amended_by is not None and amended_by not in amendments:
            raise CorpusError(f"{version['version_id']}: unknown amendment {amended_by!r}")
        effective_to = version["effective_to"]
        versions.append(
            ProvisionVersion(
                version_id=version["version_id"],
                provision_id=item["provision_id"],
                source_title=item["source_title"],
                section_ref=version["section_ref"],
                heading=item["heading"],
                effective_from=date.fromisoformat(version["effective_from"]),
                effective_to=None if effective_to is None else date.fromisoformat(effective_to),
                source_url=sources[source_key]["url"],
                text=version["text"],
                is_excerpt=version["is_excerpt"],
                amended_by=None if amended_by is None else amendments[amended_by],
                supersedes=version.get("supersedes"),
            )
        )
    return CorpusProvision(
        provision_id=item["provision_id"],
        heading=item["heading"],
        topics=tuple(item["topics"]),
        cites=tuple(item["cites"]),
        versions=tuple(versions),
    )


def _check(corpus: Corpus) -> None:
    if corpus.coverage_start > corpus.coverage_end:
        raise CorpusError("coverage ends before it starts")
    topic_ids = _unique("topic", [topic.topic_id for topic in corpus.topics])
    provision_ids = _unique("provision", [p.provision_id for p in corpus.provisions])
    _unique("version", [version.version_id for version in corpus.versions])
    used_topics: set[str] = set()
    for provision in corpus.provisions:
        if not provision.versions:
            raise CorpusError(f"{provision.provision_id}: has no versions")
        if not provision.topics:
            raise CorpusError(f"{provision.provision_id}: is indexed under no topic")
        if unknown := set(provision.topics) - topic_ids:
            raise CorpusError(f"{provision.provision_id}: unknown topics {sorted(unknown)}")
        if unknown := set(provision.cites) - provision_ids:
            raise CorpusError(f"{provision.provision_id}: cites unknown {sorted(unknown)}")
        if provision.provision_id in provision.cites:
            raise CorpusError(f"{provision.provision_id}: cites itself")
        used_topics.update(provision.topics)
        _check_versions(corpus, provision)
    if unused := topic_ids - used_topics:
        raise CorpusError(f"topics with no provision: {sorted(unused)}")


def _check_versions(corpus: Corpus, provision: CorpusProvision) -> None:
    previous: ProvisionVersion | None = None
    for version in provision.versions:
        if not version.text.strip():
            raise CorpusError(f"{version.version_id}: has no text")
        ends = version.effective_to
        if ends is not None and ends < version.effective_from:
            raise CorpusError(f"{version.version_id}: ends before it starts")
        if version.effective_from < corpus.coverage_start or (
            ends is not None and ends > corpus.coverage_end
        ):
            raise CorpusError(f"{version.version_id}: lies outside the coverage period")
        if previous is None:
            if version.supersedes is not None:
                raise CorpusError(f"{version.version_id}: supersedes a version not in the corpus")
        else:
            if previous.effective_to is None or (
                version.effective_from != previous.effective_to + timedelta(days=1)
            ):
                raise CorpusError(f"{version.version_id}: overlaps or leaves a gap after the last")
            if version.supersedes != previous.version_id:
                raise CorpusError(f"{version.version_id}: must supersede {previous.version_id}")
        previous = version


def _unique(kind: str, ids: list[str]) -> set[str]:
    if len(set(ids)) != len(ids):
        duplicates = sorted({item for item in ids if ids.count(item) > 1})
        raise CorpusError(f"duplicate {kind} ids: {duplicates}")
    return set(ids)
