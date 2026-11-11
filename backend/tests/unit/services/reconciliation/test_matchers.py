"""UC-08 step 6: the exact, fuzzy and semantic matchers, each tested on its own."""

from __future__ import annotations

from decimal import Decimal

import pytest

from finbot.domain.enums import MatchClass, MatchMethod
from finbot.domain.models.reconciliation import Thresholds
from finbot.interfaces.embedding_service import EmbeddingUnavailableError, Vector
from finbot.services.reconciliation.exact_matcher import exact_scores
from finbot.services.reconciliation.fuzzy_matcher import fuzzy_scores
from finbot.services.reconciliation.semantic_matcher import (
    EMBEDDING_BATCH,
    SemanticMatcher,
    entry_text,
    record_text,
)
from tests.unit.services.reconciliation.builders import EMPLOYER, NET, entry, pair, record

TOLERANCE = 0.1


class FakeEmbeddings:
    """Texts mentioning "zarnab" point one way, everything else the other."""

    def __init__(self, *, unavailable: bool = False) -> None:
        self.calls: list[list[str]] = []
        self._unavailable = unavailable

    async def embed(self, texts: list[str]) -> list[Vector]:
        if self._unavailable:
            raise EmbeddingUnavailableError("model not loaded")
        self.calls.append(list(texts))
        return [(1.0, 0.0) if "zarnab" in text.casefold() else (0.0, 1.0) for text in texts]


def test_exact_matching_needs_the_identical_name() -> None:
    same_name = pair(right=record(counterparty=EMPLOYER))

    (score,) = exact_scores([same_name], TOLERANCE)

    assert (score.method, score.score) == (MatchMethod.EXACT, 1.0)


def test_exact_matching_finds_the_name_inside_the_narration() -> None:
    in_narration = pair(right=record(description=f"SALARY {EMPLOYER}", counterparty=None))

    assert len(exact_scores([in_narration], TOLERANCE)) == 1


def test_exact_matching_misses_a_legal_form_written_differently() -> None:
    assert exact_scores([pair()], TOLERANCE) == ()


def test_exact_matching_needs_the_certified_amount() -> None:
    short = pair(right=record(counterparty=EMPLOYER, amount=NET - Decimal(1)))

    assert exact_scores([short], TOLERANCE) == ()


def test_fuzzy_matching_pairs_the_legal_form_variation() -> None:
    (score,) = fuzzy_scores([pair()], TOLERANCE)

    assert (score.method, score.score) == (MatchMethod.FUZZY, 1.0)


def test_fuzzy_matching_scores_a_different_payer_low() -> None:
    other = pair(right=record(description="CITY POWER DISTRIBUTION CO", counterparty=None))

    (score,) = fuzzy_scores([other], TOLERANCE)

    assert Thresholds().classify(score.score) is MatchClass.UNMATCHED


def test_fuzzy_matching_uses_the_narration_when_there_is_no_counterparty() -> None:
    no_party = pair(
        right=record(description="SALARY CREDIT ZARNAB TEXTILE MILLS PVT LTD", counterparty=None)
    )

    (score,) = fuzzy_scores([no_party], TOLERANCE)

    assert score.reasons["identity"] == 1.0


def test_a_short_credit_still_pairs_but_scores_below_a_perfect_one() -> None:
    short = pair(right=record(amount=NET - Decimal(10000)))

    (score,) = fuzzy_scores([short], TOLERANCE)

    assert Thresholds().classify(score.score) is MatchClass.MATCHED
    assert score.score < 1.0


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (0.85, MatchClass.MATCHED),
        (0.8499, MatchClass.PROBABLE),
        (0.60, MatchClass.PROBABLE),
        (0.5999, MatchClass.UNMATCHED),
    ],
)
def test_fuzzy_scores_are_classed_at_the_threshold_boundaries(
    score: float, expected: MatchClass
) -> None:
    assert Thresholds().classify(score) is expected


def test_changed_thresholds_change_the_class() -> None:
    lowered = Thresholds(match_threshold=0.75, probable_threshold=0.5)

    assert lowered.classify(0.8) is MatchClass.MATCHED


async def test_semantic_matching_recognises_the_payer_by_meaning() -> None:
    matcher = SemanticMatcher(FakeEmbeddings())
    candidate = pair(right=record(description="تنخواہ zarnab", counterparty=None))
    masked = {candidate.entry.ref: "salary from zarnab", str(candidate.record.record_id): "zarnab"}

    (score,) = await matcher.scores([candidate], masked, TOLERANCE)

    assert (score.method, score.reasons["identity"]) == (MatchMethod.SEMANTIC, 1.0)


async def test_semantic_matching_scores_unrelated_meaning_as_no_evidence() -> None:
    matcher = SemanticMatcher(FakeEmbeddings())
    candidate = pair()
    masked = {candidate.entry.ref: "salary from zarnab", str(candidate.record.record_id): "ATM"}

    (score,) = await matcher.scores([candidate], masked, TOLERANCE)

    assert score.reasons["identity"] == 0.0


async def test_semantic_matching_embeds_only_the_masked_texts_given() -> None:
    embeddings = FakeEmbeddings()
    candidate = pair()
    masked = {candidate.entry.ref: "salary from [NAME]", str(candidate.record.record_id): "[NAME]"}

    await SemanticMatcher(embeddings).scores([candidate], masked, TOLERANCE)

    assert embeddings.calls == [["[NAME]", "salary from [NAME]"]]


async def test_each_distinct_text_is_embedded_once() -> None:
    embeddings = FakeEmbeddings()
    left = entry()
    pairs = [pair(left, record()), pair(left, record())]
    masked = {left.ref: "salary", **{str(p.record.record_id): "same" for p in pairs}}

    await SemanticMatcher(embeddings).scores(pairs, masked, TOLERANCE)

    assert embeddings.calls == [["salary", "same"]]


async def test_texts_are_embedded_in_batches_of_five_thousand() -> None:
    embeddings = FakeEmbeddings()
    left = entry()
    pairs = [pair(left, record()) for _ in range(EMBEDDING_BATCH)]
    masked = {left.ref: "salary", **{str(p.record.record_id): str(i) for i, p in enumerate(pairs)}}

    await SemanticMatcher(embeddings).scores(pairs, masked, TOLERANCE)

    assert [len(call) for call in embeddings.calls] == [EMBEDDING_BATCH, 1]


async def test_an_unavailable_embedding_service_is_reported() -> None:
    candidate = pair()
    masked = {candidate.entry.ref: "a", str(candidate.record.record_id): "b"}

    with pytest.raises(EmbeddingUnavailableError):
        await SemanticMatcher(FakeEmbeddings(unavailable=True)).scores(
            [candidate], masked, TOLERANCE
        )


def test_the_texts_to_mask_describe_the_month_and_the_record() -> None:
    assert (
        entry_text(entry(employer="Zarnab")),
        record_text("SALARY", "ZARNAB"),
        record_text("ATM", None),
    ) == (
        "salary from Zarnab",
        "ZARNAB SALARY",
        "ATM",
    )


async def test_pairs_whose_amount_is_outside_the_tolerance_are_not_embedded() -> None:
    embeddings = FakeEmbeddings()
    far_off = pair(right=record(amount=NET * 2))
    masked = {far_off.entry.ref: "salary", str(far_off.record.record_id): "zarnab"}

    scores = await SemanticMatcher(embeddings).scores([far_off], masked, TOLERANCE)

    assert (scores, embeddings.calls) == ((), [])


async def test_a_month_without_a_certified_amount_is_still_embedded() -> None:
    embeddings = FakeEmbeddings()
    unknown = pair(left=entry(expected=None))
    masked = {unknown.entry.ref: "salary", str(unknown.record.record_id): "zarnab"}

    scores = await SemanticMatcher(embeddings).scores([unknown], masked, TOLERANCE)

    assert len(scores) == 1
