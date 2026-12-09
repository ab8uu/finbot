from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from finbot.domain.document_kinds import SALARY_CERTIFICATE, DocumentKind
from finbot.domain.field_values import ValueFormatError, ValueKind, normalize
from finbot.domain.models.extracted_field import IssueSeverity, ValidationIssue
from finbot.domain.salary_certificate import FieldSpec
from finbot.services.document_intelligence.field_extractor import RawField

CONSISTENCY_KINDS = frozenset({ValueKind.MONEY, ValueKind.DATE, ValueKind.TAX_YEAR})
MISSING = ValidationIssue("missing", IssueSeverity.ERROR)


@dataclass(frozen=True, slots=True)
class CheckedField:
    raw: RawField
    canonical: str | None
    issues: tuple[ValidationIssue, ...]


def normalize_value(spec: FieldSpec, text: str) -> tuple[str | None, tuple[ValidationIssue, ...]]:
    try:
        return normalize(spec.kind, text), ()
    except ValueFormatError as error:
        return None, (ValidationIssue(error.code, IssueSeverity.ERROR),)


def check_fields(
    raw_fields: Sequence[RawField], *, kind: DocumentKind = SALARY_CERTIFICATE, tax_year: int
) -> tuple[CheckedField, ...]:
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
    plain = {
        name: value
        for name, value in values.items()
        if name in specs and specs[name].kind in CONSISTENCY_KINDS
    }
    return kind.check_consistency(plain, tax_year)
