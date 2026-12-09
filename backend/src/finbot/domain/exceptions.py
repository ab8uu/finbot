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
    code: str = "finbot.error"
    http_status: int = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ServiceUnavailableError(FinBotError):
    code = "service.unavailable"
    http_status = _SERVICE_UNAVAILABLE


class InvalidCredentialsError(FinBotError):
    code = "auth.invalid_credentials"
    http_status = _UNAUTHORIZED


class InvalidTokenError(FinBotError):
    code = "auth.invalid_token"
    http_status = _UNAUTHORIZED


class InvalidEmailLinkError(FinBotError):
    code = "auth.invalid_link"
    http_status = _UNPROCESSABLE


class EmailNotVerifiedError(FinBotError):
    code = "auth.email_not_verified"
    http_status = _FORBIDDEN


class PermissionDeniedError(FinBotError):
    code = "auth.permission_denied"
    http_status = _FORBIDDEN


class RateLimitExceededError(FinBotError):
    code = "rate_limit.exceeded"
    http_status = _TOO_MANY_REQUESTS


class FieldValidationError(FinBotError):
    code = "request.validation_failed"
    http_status = _UNPROCESSABLE

    def __init__(self, field: str, reasons: Sequence[str]) -> None:
        super().__init__(f"{field} rejected: {', '.join(reasons)}")
        self.field = field
        self.reasons = list(reasons)


class DuplicateEmailError(FinBotError):
    code = "account.duplicate_email"
    http_status = _UNPROCESSABLE


class ConfirmationRequiredError(FinBotError):
    code = "consent.confirmation_required"
    http_status = _UNPROCESSABLE


class ConsentRequiredError(FinBotError):
    code = "consent.required"
    http_status = _FORBIDDEN


class DocumentNotFoundError(FinBotError):
    code = "document.not_found"
    http_status = _NOT_FOUND


class InvalidDocumentStateError(FinBotError):
    code = "document.invalid_state"
    http_status = _CONFLICT


class UnsupportedFileError(FinBotError):
    code = "document.unsupported_file"
    http_status = _UNPROCESSABLE


class FileTooLargeError(FinBotError):
    code = "document.file_too_large"
    http_status = _CONTENT_TOO_LARGE


class ConfirmationBlockedError(FinBotError):
    code = "document.fields_invalid"
    http_status = _UNPROCESSABLE


class ImportNotFoundError(FinBotError):
    code = "transactions.import_not_found"
    http_status = _NOT_FOUND


class InvalidImportStateError(FinBotError):
    code = "transactions.invalid_state"
    http_status = _CONFLICT


class ImportFileTooLargeError(FinBotError):
    code = "transactions.file_too_large"
    http_status = _CONTENT_TOO_LARGE


class TooManyRowsError(FinBotError):
    code = "transactions.too_many_rows"
    http_status = _UNPROCESSABLE


class ImportFileError(FinBotError):
    code = "transactions.unreadable_file"
    http_status = _UNPROCESSABLE

    def __init__(self, reason: str, *, row: int | None = None, column: int | None = None) -> None:
        super().__init__(f"{reason} at row {row}, column {column}")
        self.reason = reason
        self.row = row
        self.column = column


class RunNotFoundError(FinBotError):
    code = "reconciliation.run_not_found"
    http_status = _NOT_FOUND


class InvalidRunStateError(FinBotError):
    code = "reconciliation.invalid_state"
    http_status = _CONFLICT


class FindingNotFoundError(FinBotError):
    code = "finding.not_found"
    http_status = _NOT_FOUND


class InvalidFindingStateError(FinBotError):
    code = "finding.invalid_state"
    http_status = _CONFLICT


class TaxQueryNotFoundError(FinBotError):
    code = "tax_query.not_found"
    http_status = _NOT_FOUND


class TaxCalculationNotFoundError(FinBotError):
    code = "tax_calculation.not_found"
    http_status = _NOT_FOUND


class UserNotFoundError(FinBotError):
    code = "user.not_found"
    http_status = _NOT_FOUND
