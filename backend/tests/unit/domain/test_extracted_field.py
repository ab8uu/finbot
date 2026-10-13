"""UC-06: which fields need a person, and what confirming and correcting do."""

from __future__ import annotations

from uuid import uuid4

from finbot.domain.enums import FieldProtection
from finbot.domain.models.extracted_field import (
    ExtractedField,
    IssueSeverity,
    PlainValue,
    ValidationIssue,
)

THRESHOLD = 0.85
WARNING = ValidationIssue("monthly_sum_mismatch", IssueSeverity.WARNING)
ERROR = ValidationIssue("invalid_amount", IssueSeverity.ERROR)


def _field(confidence: float = 0.99, *issues: ValidationIssue) -> ExtractedField:
    return ExtractedField(
        field_id=uuid4(),
        document_id=uuid4(),
        field_name="total_tax_deducted",
        protection=FieldProtection.PLAIN,
        original=PlainValue("466000.00"),
        confidence=confidence,
        issues=issues,
    )


def test_a_confident_valid_field_is_not_flagged() -> None:
    assert _field(0.99).is_flagged(THRESHOLD) is False


def test_a_field_below_the_threshold_is_flagged() -> None:
    assert _field(0.84).is_flagged(THRESHOLD) is True


def test_a_confident_field_with_a_warning_is_flagged() -> None:
    assert _field(0.99, WARNING).is_flagged(THRESHOLD) is True


def test_confirming_clears_the_flag() -> None:
    assert _field(0.4, WARNING).confirmed().is_flagged(THRESHOLD) is False


def test_only_errors_block_confirmation() -> None:
    assert (_field(0.9, WARNING).has_errors, _field(0.9, ERROR).has_errors) == (False, True)


def test_a_correction_keeps_the_original_value() -> None:
    corrected = _field(0.4).corrected_to(PlainValue("466500.00"), ())

    assert corrected.original == PlainValue("466000.00")
    assert (corrected.current, corrected.is_confirmed) == (PlainValue("466500.00"), True)


def test_the_current_value_is_the_original_until_corrected() -> None:
    assert _field().current == PlainValue("466000.00")
