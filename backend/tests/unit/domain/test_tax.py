"""Questions are answered only once masked; calculations and verdicts keep their invariants."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from finbot.domain.enums import (
    CalculationOutcome,
    QueryLanguage,
    QueryOutcome,
    RunStatus,
    SupportStatus,
)
from finbot.domain.exceptions import FieldValidationError, InvalidRunStateError
from finbot.domain.models.tax import (
    MAX_QUESTION_LENGTH,
    CalculationResult,
    QueryResult,
    TaxCalculation,
    TaxQuery,
    VerificationResult,
    checked_question,
    question_context,
)

NOW = datetime(2026, 10, 19, 9, 0, tzinfo=UTC)
RESULT = QueryResult(language=QueryLanguage.EN, outcome=QueryOutcome.OUT_OF_SCOPE)


def _sealed() -> TaxQuery:
    return TaxQuery(
        uuid4(),
        uuid4(),
        uuid4(),
        None,
        RunStatus.QUEUED,
        NOW,
        sealed_question=b"sealed",
        wrapped_key=b"key",
    )


@pytest.mark.parametrize(("text", "reason"), [("   ", "required"), ("x" * 1001, "too_long")])
def test_a_blank_or_pasted_document_question_is_refused(text: str, reason: str) -> None:
    with pytest.raises(FieldValidationError) as caught:
        checked_question(text)

    assert caught.value.reasons == [reason]


def test_a_question_is_kept_trimmed() -> None:
    assert checked_question("  Who deducts tax?  ") == "Who deducts tax?"
    assert len(checked_question("x" * MAX_QUESTION_LENGTH)) == MAX_QUESTION_LENGTH


def test_masking_destroys_the_sealed_question_and_its_key() -> None:
    masked = _sealed().started().masked("Who deducts [NAME]'s tax?")

    assert masked.is_masked
    assert (masked.sealed_question, masked.wrapped_key) == (None, None)
    with pytest.raises(InvalidRunStateError):
        masked.masked("again")


def test_only_a_masked_question_can_be_answered() -> None:
    with pytest.raises(InvalidRunStateError, match="never masked"):
        _sealed().started().completed(NOW, RESULT)

    answered = (
        _sealed()
        .started()
        .masked("q")
        .completed(
            NOW, QueryResult(QueryLanguage.UR, QueryOutcome.ANSWERED, wants_calculation=True)
        )
    )
    assert (answered.status, answered.wants_calculation) == (RunStatus.COMPLETED, True)
    with pytest.raises(InvalidRunStateError):
        answered.started()
    with pytest.raises(InvalidRunStateError):
        answered.completed(NOW, RESULT)


def test_a_failed_question_keeps_nothing_sealed() -> None:
    failed = _sealed().started().failed(NOW, "masking_failed")

    assert (failed.status, failed.failure_reason) == (RunStatus.FAILED, "masking_failed")
    assert (failed.sealed_question, failed.wrapped_key) == (None, None)
    assert failed.is_finished


def test_each_question_has_its_own_encryption_context() -> None:
    first, second = uuid4(), uuid4()

    assert question_context(first) != question_context(second)


def test_a_calculation_runs_once() -> None:
    calculation = TaxCalculation(
        uuid4(), uuid4(), "salary_tax", 2026, {"taxable_income": "1"}, RunStatus.QUEUED, NOW
    )
    done = calculation.started().completed(
        NOW,
        CalculationResult(
            CalculationOutcome.CALCULATED,
            date(2026, 6, 30),
            rule_version="ty2026_v1",
            result=Decimal(0),
        ),
    )

    assert (done.status, done.result, done.is_finished) == (RunStatus.COMPLETED, Decimal(0), True)
    with pytest.raises(InvalidRunStateError):
        done.started()
    with pytest.raises(InvalidRunStateError):
        done.completed(NOW, CalculationResult(CalculationOutcome.DECLINED, date(2026, 6, 30)))
    assert calculation.failed(NOW, "processing_failed").failure_reason == "processing_failed"


def test_a_verdict_is_about_exactly_one_subject() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        VerificationResult(uuid4(), SupportStatus.SUPPORTED, "n", NOW)
    with pytest.raises(ValueError, match="exactly one"):
        VerificationResult(
            uuid4(), SupportStatus.SUPPORTED, "n", NOW, query_id=uuid4(), calculation_id=uuid4()
        )
