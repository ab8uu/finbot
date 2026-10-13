"""Closed vocabularies shared across layers.

Values are stable strings: they are persisted (database enums, audit entries)
and returned by the API, so renaming a member is a migration, not a refactor.
"""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """The three actors of the SRS. Registration offers only the first two (UC-01)."""

    CITIZEN = "CITIZEN"
    TAX_PROFESSIONAL = "TAX_PROFESSIONAL"
    PLATFORM_ADMIN = "PLATFORM_ADMIN"


SELF_REGISTRABLE_ROLES = frozenset({UserRole.CITIZEN, UserRole.TAX_PROFESSIONAL})


class EmailTokenPurpose(StrEnum):
    """Why a single-use email token was issued (brief section 7, ``email_tokens``)."""

    VERIFY = "VERIFY"
    RESET = "RESET"


class AuditAction(StrEnum):
    """Every state-changing account event (NFR-DAT-02). Details never hold PII."""

    ACCOUNT_REGISTERED = "account.registered"
    ADMIN_SEEDED = "account.admin_seeded"
    REGISTRATION_EXISTING_EMAIL = "account.registration_existing_email"
    EMAIL_VERIFIED = "account.email_verified"
    VERIFICATION_EMAIL_SENT = "account.verification_email_sent"
    LOGIN_SUCCEEDED = "session.login_succeeded"
    LOGIN_FAILED = "session.login_failed"
    ACCOUNT_LOCKED = "session.account_locked"
    REFRESH_TOKEN_REUSED = "session.refresh_token_reused"
    LOGGED_OUT = "session.logged_out"
    PASSWORD_RESET_REQUESTED = "password.reset_requested"
    PASSWORD_RESET_COMPLETED = "password.reset_completed"
    PASSWORD_CHANGED = "password.changed"
    PROFILE_UPDATED = "profile.updated"
    EMAIL_CHANGED = "profile.email_changed"
    CONSENT_GRANTED = "consent.granted"
    CONSENT_WITHDRAWN = "consent.withdrawn"
    DOCUMENT_UPLOADED = "document.uploaded"
    DOCUMENT_MASKED = "document.masked"
    DOCUMENT_EXTRACTION_STARTED = "document.extraction_started"
    DOCUMENT_EXTRACTED = "document.extracted"
    DOCUMENT_NEEDS_REVIEW = "document.needs_review"
    DOCUMENT_REJECTED = "document.rejected"
    DOCUMENT_PROCESSING_RETRIED = "document.processing_retried"
    DOCUMENT_FIELD_CORRECTED = "document.field_corrected"
    DOCUMENT_CONFIRMED = "document.confirmed"
    DOCUMENT_DISCARDED = "document.discarded"


class LoginFailureReason(StrEnum):
    """Recorded in the audit trail only - the client always sees one generic failure."""

    UNKNOWN_ACCOUNT = "unknown_account"
    WRONG_PASSWORD = "wrong_password"
    ACCOUNT_LOCKED = "account_locked"


class DocumentType(StrEnum):
    """Document kinds FinBot can read. M2 supports the demo document only (decisions log)."""

    SALARY_CERTIFICATE = "SALARY_CERTIFICATE"


class DocumentStatus(StrEnum):
    """The document lifecycle of SRS Figure 4.20, and nothing more."""

    UPLOADED = "UPLOADED"
    MASKED = "MASKED"
    EXTRACTING = "EXTRACTING"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    EXTRACTED = "EXTRACTED"
    REJECTED = "REJECTED"
    DISCARDED = "DISCARDED"


class RejectionReason(StrEnum):
    """Why a document entered Rejected; shown to the owner as a stable code."""

    UNREADABLE_FILE = "unreadable_file"
    IMAGE_QUALITY_TOO_LOW = "image_quality_too_low"
    UNSUPPORTED_DOCUMENT_TYPE = "unsupported_document_type"
    OCR_FAILED = "ocr_failed"
    MASKING_FAILED = "masking_failed"
    PROCESSING_FAILED = "processing_failed"


class FieldProtection(StrEnum):
    """How an extracted value is held at rest (brief section 8, pipeline order).

    PLAIN       amounts, dates, designations: stored as text.
    IDENTIFIER  CNIC, NTN, account numbers: keyed hash plus last four only.
    ENCRYPTED   personal names: encrypted with the document's data key.
    """

    PLAIN = "PLAIN"
    IDENTIFIER = "IDENTIFIER"
    ENCRYPTED = "ENCRYPTED"


class JobType(StrEnum):
    """Background work recorded in the ``jobs`` table."""

    DOCUMENT_INGESTION = "DOCUMENT_INGESTION"


class JobStatus(StrEnum):
    """Brief section 7. A job cancelled by consent withdrawal is FAILED with that reason."""

    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
