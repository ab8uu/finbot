"""One field read from a document, with its confidence and review state (UC-06).

The value read from the document (``original``) is never overwritten; a
user's correction goes into ``corrected`` beside it (UC-04 post-condition 3).
How a value is held depends on its protection: identifiers are reduced to a
keyed digest plus the last four characters, and names are encrypted.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from uuid import UUID

from finbot.domain.enums import FieldProtection


@dataclass(frozen=True, slots=True)
class PlainValue:
    """A value that is not personal data, stored as normalised text."""

    text: str


@dataclass(frozen=True, slots=True)
class ProtectedIdentifier:
    """A CNIC, NTN or account number: equality-matchable, never readable."""

    digest: str
    last4: str


@dataclass(frozen=True, slots=True)
class EncryptedText:
    """A personal name, encrypted with the document's data key."""

    ciphertext: bytes


StoredValue = PlainValue | ProtectedIdentifier | EncryptedText


@dataclass(frozen=True, slots=True)
class SourceRegion:
    """Where on which page a value was read, as fractions of the page size.

    Fractions rather than pixels, so the review screen can draw the box over
    the page at whatever size it displays it.
    """

    page: int
    x: float
    y: float
    width: float
    height: float


class IssueSeverity(StrEnum):
    """ERROR blocks confirmation (UC-06 E1.6); WARNING only flags the field."""

    ERROR = "ERROR"
    WARNING = "WARNING"


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """A stable reason code the UI turns into a message."""

    code: str
    severity: IssueSeverity


@dataclass(frozen=True, slots=True)
class ExtractedField:
    """A named value, how sure the system is of it, and whether a person checked it."""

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
        """The value now in force: the correction if there is one, else what was read."""
        return self.corrected if self.corrected is not None else self.original

    @property
    def has_errors(self) -> bool:
        """A value that fails validation cannot be confirmed."""
        return any(issue.severity is IssueSeverity.ERROR for issue in self.issues)

    def is_flagged(self, threshold: float) -> bool:
        """Needs a person: unconfirmed and either uncertain or failing a check (FR-DOC-05)."""
        return not self.is_confirmed and (self.confidence < threshold or bool(self.issues))

    def corrected_to(
        self, value: StoredValue, issues: tuple[ValidationIssue, ...]
    ) -> ExtractedField:
        """A person's value replaces the current one; it counts as checked."""
        return replace(self, corrected=value, issues=issues, is_confirmed=True)

    def confirmed(self) -> ExtractedField:
        """A person accepts the value as read. Callers check ``has_errors`` first."""
        return replace(self, is_confirmed=True)
