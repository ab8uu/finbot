"""Domain exception hierarchy.

Every exception FinBot raises deliberately derives from ``FinBotError`` and
carries a stable machine-readable ``code``. The gateway maps that code to an
RFC 7807 problem response, so clients branch on the code and never on message
text, which is free to change.
"""

from __future__ import annotations

from collections.abc import Sequence

_UNAUTHORIZED = 401
_FORBIDDEN = 403
_NOT_FOUND = 404
_CONFLICT = 409
_CONTENT_TOO_LARGE = 413
_UNPROCESSABLE = 422
_TOO_MANY_REQUESTS = 429
_SERVICE_UNAVAILABLE = 503


class FinBotError(Exception):
    """Base class for every deliberate FinBot failure."""

    code: str = "finbot.error"
    http_status: int = 500

    def __init__(self, message: str) -> None:
        """Keep the message for logs; clients see only the code and a safe title."""
        super().__init__(message)
        self.message = message


class ServiceUnavailableError(FinBotError):
    """A backing store is unreachable (UC-01 E2.4, UC-02 E2.3, UC-03 E3.5)."""

    code = "service.unavailable"
    http_status = _SERVICE_UNAVAILABLE


class InvalidCredentialsError(FinBotError):
    """Wrong email, wrong password or a locked account - deliberately indistinguishable.

    UC-02 E1.3 requires the lockout message to equal the wrong-credentials one,
    so all three causes share this single error and code.
    """

    code = "auth.invalid_credentials"
    http_status = _UNAUTHORIZED


class InvalidTokenError(FinBotError):
    """An access or refresh token is missing, malformed, expired or revoked (UC-02 E3)."""

    code = "auth.invalid_token"
    http_status = _UNAUTHORIZED


class InvalidEmailLinkError(FinBotError):
    """A confirmation or reset link is unknown, already used or expired.

    422, not 400: the request is well-formed, but the token it carries cannot
    be acted on - the same class of refusal as a business-rule violation.
    """

    code = "auth.invalid_link"
    http_status = _UNPROCESSABLE


class EmailNotVerifiedError(FinBotError):
    """UC-02 A3.3: the feature needs a confirmed email address."""

    code = "auth.email_not_verified"
    http_status = _FORBIDDEN


class PermissionDeniedError(FinBotError):
    """FR-ACC-03: the caller's role may not use this feature."""

    code = "auth.permission_denied"
    http_status = _FORBIDDEN


class RateLimitExceededError(FinBotError):
    """Too many attempts from one client in the current window."""

    code = "rate_limit.exceeded"
    http_status = _TOO_MANY_REQUESTS


class FieldValidationError(FinBotError):
    """A business rule rejected one or more fields; reasons are stable codes."""

    code = "request.validation_failed"
    http_status = _UNPROCESSABLE

    def __init__(self, field: str, reasons: Sequence[str]) -> None:
        """Name the field and every reason it was refused."""
        super().__init__(f"{field} rejected: {', '.join(reasons)}")
        self.field = field
        self.reasons = list(reasons)


class DuplicateEmailError(FinBotError):
    """Two registrations raced for one address; never shown to a client as such."""

    code = "account.duplicate_email"
    http_status = _UNPROCESSABLE


class ConfirmationRequiredError(FinBotError):
    """UC-03 E2.3: consent withdrawal needs the consequences to be acknowledged."""

    code = "consent.confirmation_required"
    http_status = _UNPROCESSABLE


class ConsentRequiredError(FinBotError):
    """UC-04 A1.2: documents are processed only with consent on record."""

    code = "consent.required"
    http_status = _FORBIDDEN


class DocumentNotFoundError(FinBotError):
    """No such document - or one that belongs to someone else, which reads the same."""

    code = "document.not_found"
    http_status = _NOT_FOUND


class InvalidDocumentStateError(FinBotError):
    """The request needs a state the document is not in (SRS Figure 4.20)."""

    code = "document.invalid_state"
    http_status = _CONFLICT


class UnsupportedFileError(FinBotError):
    """UC-04 E1.2: not a PDF, JPG or PNG, or not readable as one."""

    code = "document.unsupported_file"
    http_status = _UNPROCESSABLE


class FileTooLargeError(FinBotError):
    """UC-04 precondition 3: files are limited to 10 MB."""

    code = "document.file_too_large"
    http_status = _CONTENT_TOO_LARGE


class ConfirmationBlockedError(FinBotError):
    """UC-06 E1.6: a field still fails validation, so the record cannot be confirmed."""

    code = "document.fields_invalid"
    http_status = _UNPROCESSABLE


class ImportNotFoundError(FinBotError):
    """No such transaction import for this user."""

    code = "transactions.import_not_found"
    http_status = _NOT_FOUND


class InvalidImportStateError(FinBotError):
    """The request needs a state the import is not in."""

    code = "transactions.invalid_state"
    http_status = _CONFLICT


class ImportFileTooLargeError(FinBotError):
    """UC-07 precondition 2: record files are limited to 20 MB."""

    code = "transactions.file_too_large"
    http_status = _CONTENT_TOO_LARGE


class TooManyRowsError(FinBotError):
    """UC-07 E4.6: more than 50,000 rows; the user is asked to split the file."""

    code = "transactions.too_many_rows"
    http_status = _UNPROCESSABLE


class ImportFileError(FinBotError):
    """UC-07 E1.1: the file cannot be parsed. Names the row and column, never the value.

    ``row`` and ``column`` are 1-based positions in the file; either may be None
    when the problem is not tied to one cell (an unreadable file as a whole).
    """

    code = "transactions.unreadable_file"
    http_status = _UNPROCESSABLE

    def __init__(self, reason: str, *, row: int | None = None, column: int | None = None) -> None:
        """Keep the position and a stable reason code."""
        super().__init__(f"{reason} at row {row}, column {column}")
        self.reason = reason
        self.row = row
        self.column = column


class RunNotFoundError(FinBotError):
    """No such reconciliation run for this user."""

    code = "reconciliation.run_not_found"
    http_status = _NOT_FOUND


class InvalidRunStateError(FinBotError):
    """The request needs a state the run is not in."""

    code = "reconciliation.invalid_state"
    http_status = _CONFLICT


class FindingNotFoundError(FinBotError):
    """No such finding for this user."""

    code = "finding.not_found"
    http_status = _NOT_FOUND


class InvalidFindingStateError(FinBotError):
    """A decision was already recorded for this finding (UC-09 step 8)."""

    code = "finding.invalid_state"
    http_status = _CONFLICT


class TaxQueryNotFoundError(FinBotError):
    """No such question or conversation for this user (UC-10)."""

    code = "tax_query.not_found"
    http_status = _NOT_FOUND


class TaxCalculationNotFoundError(FinBotError):
    """No such calculation for this user (UC-11)."""

    code = "tax_calculation.not_found"
    http_status = _NOT_FOUND


class UserNotFoundError(FinBotError):
    """No such account (admin dashboard)."""

    code = "user.not_found"
    http_status = _NOT_FOUND
