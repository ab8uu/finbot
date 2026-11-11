"""UC-06 Review Extracted Fields: check corrections, then confirm the record.

Corrections are not stored one by one. A person may check any value against
the rules as often as they like (step 6), but nothing is saved until they
confirm the record (steps 7-8), and then every correction and the
confirmation are saved together. That is how A3.7 holds: leaving without
confirming stores nothing partial.

On confirmation every field counts as checked by a person. A value that is
missing or malformed blocks it (E1.6); a consistency warning does not,
because the person has now seen it and vouched for the record. The value
read from the document is never overwritten - corrections sit beside it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from uuid import UUID

from finbot.application.document_service import owned_document
from finbot.domain.document_kinds import kind_of
from finbot.domain.enums import AuditAction, DocumentStatus
from finbot.domain.exceptions import (
    ConfirmationBlockedError,
    DocumentNotFoundError,
    FieldValidationError,
    InvalidDocumentStateError,
)
from finbot.domain.models.audit import document_event
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import (
    ExtractedField,
    IssueSeverity,
    PlainValue,
    ValidationIssue,
)
from finbot.domain.salary_certificate import FieldSpec
from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.services.document_intelligence.field_normalizer import (
    consistency_warnings,
    normalize_value,
)
from finbot.services.document_intelligence.field_protection import FieldProtector

UNKNOWN_FIELD = "unknown_field"


@dataclass(frozen=True, slots=True)
class CheckedValue:
    """A candidate value after the rules: its canonical form, or why it is refused."""

    field_name: str
    canonical: str | None
    issues: tuple[ValidationIssue, ...]


class DocumentReviewService:
    """Checks and confirms; the only writer of corrections."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        cipher: IDocumentCipher,
        field_protector: FieldProtector,
        clock: IClock,
    ) -> None:
        """Everything is injected; this class reads no configuration."""
        self._unit_of_work = unit_of_work
        self._cipher = cipher
        self._protector = field_protector
        self._clock = clock

    async def check_value(
        self, user_id: UUID, document_id: UUID, field_name: str, value: str
    ) -> CheckedValue:
        """UC-06 step 6 without saving: would this value be accepted?"""
        async with self._unit_of_work() as unit:
            document = await owned_document(unit, user_id, document_id)
        canonical, issues = normalize_value(_spec(document, field_name), value)
        return CheckedValue(field_name, canonical, issues)

    async def confirm(
        self, user_id: UUID, document_id: UUID, corrections: Mapping[str, str]
    ) -> FinancialDocument:
        """UC-06 steps 7-8: apply every correction, confirm every field, move to Extracted."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            document = await owned_document(unit, user_id, document_id, for_update=True)
            if not document.is_reviewable:
                raise InvalidDocumentStateError("only a processed document can be confirmed")
            fields = list(await unit.documents.list_fields(document_id))
            corrected = self._apply(document, fields, corrections)
            blocking = sorted(field.field_name for field in corrected if field.has_errors)
            if blocking:
                raise ConfirmationBlockedError(f"fields still invalid: {', '.join(blocking)}")
            for field in corrected:
                await unit.documents.save_field(field)
            for field_name in sorted(corrections):
                await unit.audit.record(
                    document_event(
                        AuditAction.DOCUMENT_FIELD_CORRECTED,
                        now,
                        actor_id=user_id,
                        document_id=document_id,
                        field=field_name,
                    )
                )
            confirmed = (
                document.moved_to(DocumentStatus.EXTRACTED)
                if document.status is DocumentStatus.NEEDS_REVIEW
                else document
            )
            await unit.documents.save(confirmed)
            await unit.audit.record(
                document_event(
                    AuditAction.DOCUMENT_CONFIRMED,
                    now,
                    actor_id=user_id,
                    document_id=document_id,
                    corrections=len(corrections),
                )
            )
            await unit.commit()
            return confirmed

    def _apply(
        self,
        document: FinancialDocument,
        fields: Sequence[ExtractedField],
        corrections: Mapping[str, str],
    ) -> list[ExtractedField]:
        """Each field corrected (or kept) and confirmed, with warnings recomputed."""
        by_name = {field.field_name: field for field in fields}
        unknown = sorted(set(corrections) - set(by_name))
        if unknown:
            raise FieldValidationError(unknown[0], [UNKNOWN_FIELD])
        if document.wrapped_data_key is None:
            raise DocumentNotFoundError("document content no longer exists")
        key = self._cipher.unwrap(document.wrapped_data_key)
        canonical_plain: dict[str, str] = {}
        result: dict[str, ExtractedField] = {}
        for name, field in by_name.items():
            spec = _spec(document, name)
            if name in corrections:
                canonical, errors = normalize_value(spec, corrections[name])
                if canonical is None:
                    raise FieldValidationError(name, [issue.code for issue in errors])
                stored = self._protector.protect(
                    spec, canonical, data_key=key, document_id=document.document_id
                )
                result[name] = field.corrected_to(stored, ())
            else:
                result[name] = field.confirmed()
            current = result[name].current
            if isinstance(current, PlainValue):
                canonical_plain[name] = current.text
        warnings = consistency_warnings(
            canonical_plain,
            {name: _spec(document, name) for name in by_name},
            kind=kind_of(document.document_type),
            tax_year=document.tax_year,
        )
        return [
            _with_issues(field, warnings.get(name, ()), corrected=name in corrections)
            for name, field in result.items()
        ]


def _spec(document: FinancialDocument, field_name: str) -> FieldSpec:
    spec = kind_of(document.document_type).spec_for(field_name, document.tax_year)
    if spec is None:
        raise FieldValidationError(field_name, [UNKNOWN_FIELD])
    return spec


def _with_issues(
    field: ExtractedField, warnings: tuple[ValidationIssue, ...], *, corrected: bool
) -> ExtractedField:
    """Recomputed warnings, plus any error an uncorrected field still carries."""
    kept_errors = (
        ()
        if corrected
        else tuple(issue for issue in field.issues if issue.severity is IssueSeverity.ERROR)
    )
    return replace(field, issues=kept_errors + warnings)
