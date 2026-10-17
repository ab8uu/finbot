from __future__ import annotations

import pytest

from finbot.domain.models.knowledge_base import ProvisionVersion
from finbot.services.retrieval.embedding_texts import topic_text, version_text
from finbot.services.retrieval.topic_lookup import detect_topics
from tests.unit.services.retrieval.knowledge_base import CORPUS


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Who deducts tax from my salary?", ["salary_income", "salary_withholding"]),
        ("میری تنخواہ سے ٹیکس کون منہا کرتا ہے؟", ["salary_income", "salary_withholding"]),
        ("Meri tankhwah se tax kaun kaat'ta hai?", ["salary_income", "salary_withholding"]),
        ("Is a SURCHARGE due above one crore?", ["surcharge"]),
        ("What is the capital of France?", []),
    ],
)
def test_topics_are_found_by_their_aliases_in_any_language(
    question: str, expected: list[str]
) -> None:
    assert detect_topics(question, CORPUS.topics) == expected


def test_an_alias_matches_only_at_the_start_of_a_word() -> None:
    # "rate" is not an alias, but "tax rate" is; "corporate tax rate" still names it.
    assert detect_topics("corporate tax rates", CORPUS.topics) == ["salaried_individual_rates"]
    assert detect_topics("an inaccurate return", CORPUS.topics) == ["return_filing"]
    assert detect_topics("unemployed", CORPUS.topics) == []


def test_more_aliases_matched_rank_a_topic_first() -> None:
    found = detect_topics("donation and pension fund tax credit for my salary", CORPUS.topics)

    assert found[0] == "tax_credits"


def test_the_embedded_text_leads_with_what_the_provision_is() -> None:
    version: ProvisionVersion = next(
        v for v in CORPUS.versions if v.version_id == "ITO2001-S149-1-SALARY-WITHHOLDING"
    )

    text = version_text(version)

    assert text.startswith(
        "Salary (deduction of tax at source). Income Tax Ordinance, 2001, Section 149(1).\n149."
    )
    assert topic_text(CORPUS.topics[0]).startswith("Salary income. What counts as salary")


def test_two_aliases_matching_one_word_count_once() -> None:
    # "tankhwa" and "tankhwah" both match "tankhwah"; "employer" and "kaat" are two words.
    found = detect_topics("Kya employer tankhwah se tax kaat'ta hai?", CORPUS.topics)

    assert found == ["salary_withholding", "salary_income"]
