from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from uuid import UUID

from finbot.domain.enums import FieldProtection


@dataclass(frozen=True, slots=True)
class PlainValue:
    text: str


@dataclass(frozen=True, slots=True)
class ProtectedIdentifier:
    digest: str
    last4: str


@dataclass(frozen=True, slots=True)
class EncryptedText:
    ciphertext: bytes


StoredValue = PlainValue | ProtectedIdentifier | EncryptedText


@dataclass(frozen=True, slots=True)
class SourceRegion:
    page: int
    x: float
    y: float
    width: float
    height: float


class IssueSeverity(StrEnum):
    ERROR = "ERROR"
    WARNING = "WARNING"


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    severity: IssueSeverity


@dataclass(frozen=True, slots=True)
class ExtractedField:
    field_id: UUID
    document_id: UUID
    field_name: str
    protection: FieldProtection
    original: StoredValue | None
    confidence: float
    source_region: SourceRegion | None = None
    issues: tuple[ValidationIssue, ...] = ()
    corrected: StoredValue | None = None
    is_confirmed: bool = False

    @property
    def current(self) -> StoredValue | None:
        return self.corrected if self.corrected is not None else self.original

    @property
    def has_errors(self) -> bool:
        return any(issue.severity is IssueSeverity.ERROR for issue in self.issues)

    def is_flagged(self, threshold: float) -> bool:
        return not self.is_confirmed and (self.confidence < threshold or bool(self.issues))

    def corrected_to(
        self, value: StoredValue, issues: tuple[ValidationIssue, ...]
    ) -> ExtractedField:
        return replace(self, corrected=value, issues=issues, is_confirmed=True)

    def confirmed(self) -> ExtractedField:
        return replace(self, is_confirmed=True)
