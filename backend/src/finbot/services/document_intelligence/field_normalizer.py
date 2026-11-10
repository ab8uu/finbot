"""Normalising extracted text and applying the validation rules (UC-04 steps 8-9).

Every field ends up with its canonical value (or none) and its issues:
an ERROR when the value is missing or malformed, and WARNINGs from the
certificate's consistency rules. The same rules check a user's correction
(UC-06 step 6), so a person is held to the standard the extractor is.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from finbot.domain.document_kinds import SALARY_CERTIFICATE, DocumentKind
from finbot.domain.field_values import ValueFormatError, ValueKind, normalize
from finbot.domain.models.extracted_field import IssueSeverity, ValidationIssue
from finbot.domain.salary_certificate import FieldSpec
from finbot.services.document_intelligence.field_extractor import RawField

# Kinds whose canonical values the consistency rules read (all stored as plain text).
CONSISTENCY_KINDS = frozenset({ValueKind.MONEY, ValueKind.DATE, ValueKind.TAX_YEAR})
MISSING = ValidationIssue("missing", IssueSeverity.ERROR)


@dataclass(frozen=True, slots=True)
class CheckedField:
    """A field after normalisation and validation."""

    raw: RawField
    canonical: str | None
    issues: tuple[ValidationIssue, ...]


def normalize_value(spec: FieldSpec, text: str) -> tuple[str | None, tuple[ValidationIssue, ...]]:
    """One value's canonical form, or no value and the ERROR saying why."""
    try:
        return normalize(spec.kind, text), ()
    except ValueFormatError as error:
        return None, (ValidationIssue(error.code, IssueSeverity.ERROR),)


def check_fields(
    raw_fields: Sequence[RawField], *, kind: DocumentKind = SALARY_CERTIFICATE, tax_year: int
) -> tuple[CheckedField, ...]:
    """Normalise every field, then apply the cross-field rules to those that parsed."""
    normalised: list[tuple[RawField, str | None, tuple[ValidationIssue, ...]]] = []
    for raw in raw_fields:
        if raw.raw_text is None:
            normalised.append((raw, None, (MISSING,) if raw.spec.required else ()))
        else:
            normalised.append((raw, *normalize_value(raw.spec, raw.raw_text)))
    warnings = consistency_warnings(
        {raw.spec.name: canonical for raw, canonical, _ in normalised if canonical is not None},
        {raw.spec.name: raw.spec for raw, _, _ in normalised},
        kind=kind,
        tax_year=tax_year,
    )
    return tuple(
        CheckedField(raw, canonical, issues + warnings.get(raw.spec.name, ()))
        for raw, canonical, issues in normalised
    )


def consistency_warnings(
    values: Mapping[str, str],
    specs: Mapping[str, FieldSpec],
    *,
    kind: DocumentKind = SALARY_CERTIFICATE,
    tax_year: int,
) -> dict[str, tuple[ValidationIssue, ...]]:
    """The kind's cross-field rules over the plain values among ``values``."""
    plain = {
        name: value
        for name, value in values.items()
        if name in specs and specs[name].kind in CONSISTENCY_KINDS
    }
    return kind.check_consistency(plain, tax_year)
