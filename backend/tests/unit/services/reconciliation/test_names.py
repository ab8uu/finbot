"""Name keys for exact matching and name similarity for fuzzy matching."""

from __future__ import annotations

import pytest

from finbot.services.reconciliation.names import (
    contains_key,
    folded_name,
    identity_key,
    name_similarity,
)
from tests.unit.services.reconciliation.builders import EMPLOYER, STATEMENT_NAME


def test_the_identity_key_folds_case_and_punctuation_only() -> None:
    assert identity_key("Zarnab  Textile, Mills (Pvt.) Ltd.") == "zarnab textile mills pvt ltd"


def test_legal_forms_are_not_equal_under_the_identity_key() -> None:
    assert identity_key(EMPLOYER) != identity_key(STATEMENT_NAME)


def test_legal_forms_are_written_one_way_for_fuzzy_matching() -> None:
    assert folded_name(EMPLOYER) == folded_name(STATEMENT_NAME)


def test_filler_words_are_dropped() -> None:
    assert folded_name("M/s Ali and Sons") == folded_name("Ali & Sons")


def test_a_key_is_found_only_as_whole_words() -> None:
    assert (contains_key("PAY ALI TRADERS", "ali"), contains_key("PAY KHALID", "ali")) == (
        True,
        False,
    )


def test_an_empty_key_is_never_found() -> None:
    assert contains_key("anything", "") is False


def test_a_name_inside_a_narration_matches_fully() -> None:
    narration = f"SALARY CREDIT {STATEMENT_NAME} 2025-07"

    assert name_similarity(EMPLOYER, narration) == 1.0


@pytest.mark.parametrize("other", ["CITY POWER DISTRIBUTION CO", "ATM CASH WITHDRAWAL"])
def test_a_different_payer_is_dissimilar(other: str) -> None:
    assert name_similarity(EMPLOYER, other) < 0.6


def test_one_misread_letter_still_matches_closely() -> None:
    assert name_similarity(EMPLOYER, "ZARNAB TEXTlLE MILLS PVT LTD") > 0.9


def test_empty_text_has_no_similarity() -> None:
    assert name_similarity(EMPLOYER, "") == 0.0


def test_initials_of_three_letters_stand_for_the_name() -> None:
    assert name_similarity(EMPLOYER, "SAL CR ZTM 2025-07") >= 0.85


def test_two_letters_or_initials_inside_a_word_do_not() -> None:
    assert name_similarity("Bismillah Traders", "IBFT TO BT") < 0.85
    assert name_similarity(EMPLOYER, "SAL CR ZTMX 2025-07") < 0.85
