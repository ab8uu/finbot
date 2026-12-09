from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    CITIZEN = "CITIZEN"
    TAX_PROFESSIONAL = "TAX_PROFESSIONAL"
    PLATFORM_ADMIN = "PLATFORM_ADMIN"


SELF_REGISTRABLE_ROLES = frozenset({UserRole.CITIZEN, UserRole.TAX_PROFESSIONAL})


class EmailTokenPurpose(StrEnum):
    VERIFY = "VERIFY"
    RESET = "RESET"


class AuditAction(StrEnum):
    ACCOUNT_REGISTERED = "account.registered"
    ACCOUNT_CLOSED = "account.closed"
    ADMIN_SEEDED = "account.admin_seeded"
    REGISTRATION_EXISTING_EMAIL = "account.registration_existing_email"
    EMAIL_VERIFIED = "account.email_verified"
    VERIFICATION_EMAIL_SENT = "account.verification_email_sent"
    LOGIN_SUCCEEDED = "session.login_succeeded"
    LOGIN_FAILED = "session.login_failed"
    ACCOUNT_LOCKED = "session.account_locked"
    REFRESH_TOKEN_REUSED = "session.refresh_token_reused"
    LOGGED_OUT = "session.logged_out"
    OTHER_SESSIONS_ENDED = "session.other_sessions_ended"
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
    TRANSACTIONS_UPLOADED = "transactions.uploaded"
    TRANSACTIONS_MAPPING_CONFIRMED = "transactions.mapping_confirmed"
    TRANSACTIONS_IMPORTED = "transactions.imported"
    TRANSACTIONS_IMPORT_RETRIED = "transactions.import_retried"
    TRANSACTIONS_IMPORT_FAILED = "transactions.import_failed"
    TRANSACTIONS_IMPORT_EXPIRED = "transactions.import_expired"
    TRANSACTIONS_DELETED = "transactions.deleted"
    TRANSACTION_RECORD_CORRECTED = "transactions.record_corrected"
    TRANSACTION_RECORD_REMOVED = "transactions.record_removed"
    RECONCILIATION_REQUESTED = "reconciliation.requested"
    RECONCILIATION_STARTED = "reconciliation.started"
    RECONCILIATION_RETRIED = "reconciliation.retried"
    RECONCILIATION_COMPLETED = "reconciliation.completed"
    RECONCILIATION_FAILED = "reconciliation.failed"
    RECONCILIATION_CONTENT_CLEARED = "reconciliation.content_cleared"
    FINDING_RESOLVED = "finding.resolved"
    FINDING_RECHECKED = "finding.rechecked"
    FINDING_ACCEPTED = "finding.accepted"
    FINDING_ESCALATED = "finding.escalated"
    KNOWLEDGE_BASE_PUBLISHED = "knowledge_base.published"
    ADMIN_USER_SUSPENDED = "admin.user_suspended"
    ADMIN_USER_REINSTATED = "admin.user_reinstated"
    ADMIN_USER_UNLOCKED = "admin.user_unlocked"
    ADMIN_USER_SIGNED_OUT = "admin.user_signed_out"
    ADMIN_ROLE_CHANGED = "admin.role_changed"
    EVIDENCE_RETRIEVED = "evidence.retrieved"
    EVIDENCE_RETRIEVAL_DECLINED = "evidence.retrieval_declined"
    TAX_QUESTION_ASKED = "tax_question.asked"
    TAX_QUESTION_ANSWERED = "tax_question.answered"
    TAX_QUESTION_ESCALATED = "tax_question.escalated"
    TAX_QUESTION_FAILED = "tax_question.failed"
    TAX_CALCULATION_REQUESTED = "tax_calculation.requested"
    TAX_CALCULATION_COMPLETED = "tax_calculation.completed"
    TAX_CALCULATION_DECLINED = "tax_calculation.declined"
    TAX_CALCULATION_FAILED = "tax_calculation.failed"
    RULE_VERSION_BLOCKED = "rule.version_blocked"
    TAX_CONTENT_CLEARED = "tax.content_cleared"


class LoginFailureReason(StrEnum):
    UNKNOWN_ACCOUNT = "unknown_account"
    WRONG_PASSWORD = "wrong_password"
    ACCOUNT_LOCKED = "account_locked"
    ACCOUNT_SUSPENDED = "account_suspended"


class DocumentType(StrEnum):
    SALARY_CERTIFICATE = "SALARY_CERTIFICATE"
    WITHHOLDING_CERTIFICATE = "WITHHOLDING_CERTIFICATE"
    INVOICE = "INVOICE"
    BANK_STATEMENT = "BANK_STATEMENT"


class DocumentStatus(StrEnum):
    UPLOADED = "UPLOADED"
    MASKED = "MASKED"
    EXTRACTING = "EXTRACTING"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    EXTRACTED = "EXTRACTED"
    REJECTED = "REJECTED"
    DISCARDED = "DISCARDED"


class RejectionReason(StrEnum):
    UNREADABLE_FILE = "unreadable_file"
    IMAGE_QUALITY_TOO_LOW = "image_quality_too_low"
    UNSUPPORTED_DOCUMENT_TYPE = "unsupported_document_type"
    OCR_FAILED = "ocr_failed"
    MASKING_FAILED = "masking_failed"
    PROCESSING_FAILED = "processing_failed"


class FieldProtection(StrEnum):
    PLAIN = "PLAIN"
    IDENTIFIER = "IDENTIFIER"
    ENCRYPTED = "ENCRYPTED"


class JobType(StrEnum):
    DOCUMENT_INGESTION = "DOCUMENT_INGESTION"
    TRANSACTION_IMPORT = "TRANSACTION_IMPORT"
    RECONCILIATION = "RECONCILIATION"
    TAX_QUERY = "TAX_QUERY"
    TAX_CALCULATION = "TAX_CALCULATION"


class JobStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class ImportFileFormat(StrEnum):
    CSV = "CSV"
    XLSX = "XLSX"
    JSON = "JSON"


class ImportStatus(StrEnum):
    AWAITING_MAPPING = "AWAITING_MAPPING"
    IMPORTING = "IMPORTING"
    IMPORTED = "IMPORTED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class RecordField(StrEnum):
    DATE = "date"
    DESCRIPTION = "description"
    AMOUNT = "amount"
    CATEGORY = "category"
    COUNTERPARTY = "counterparty"
    REFERENCE = "reference"


REQUIRED_RECORD_FIELDS = frozenset({RecordField.DATE, RecordField.DESCRIPTION, RecordField.AMOUNT})


class MappingSource(StrEnum):
    SUGGESTED = "SUGGESTED"
    PREVIOUS_IMPORT = "PREVIOUS_IMPORT"


class DateFormat(StrEnum):
    DAY_MONTH_YEAR = "DD/MM/YYYY"
    MONTH_DAY_YEAR = "MM/DD/YYYY"
    YEAR_MONTH_DAY = "YYYY-MM-DD"
    DAY_MONTH_NAME_YEAR = "DD-MMM-YYYY"


class RunStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class MatchMethod(StrEnum):
    EXACT = "EXACT"
    FUZZY = "FUZZY"
    SEMANTIC = "SEMANTIC"


class MatchClass(StrEnum):
    MATCHED = "MATCHED"
    PROBABLE = "PROBABLE"
    UNMATCHED = "UNMATCHED"


class FindingType(StrEnum):
    MISSING = "MISSING"
    DUPLICATE = "DUPLICATE"
    INCONSISTENT_AMOUNT = "INCONSISTENT_AMOUNT"
    TAX_FIELD_MISMATCH = "TAX_FIELD_MISMATCH"
    UNUSUAL_PATTERN = "UNUSUAL_PATTERN"


class Severity(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ResolutionStatus(StrEnum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    ACCEPTED = "ACCEPTED"
    ESCALATED = "ESCALATED"


class KnowledgeBaseStatus(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    RETIRED = "RETIRED"


class EffectiveDateSource(StrEnum):
    TRANSACTION_DATE = "TRANSACTION_DATE"
    SELECTED_TAX_YEAR = "SELECTED_TAX_YEAR"
    DOCUMENT_TAX_YEAR = "DOCUMENT_TAX_YEAR"
    CURRENT_TAX_YEAR = "CURRENT_TAX_YEAR"


class RetrievalMode(StrEnum):
    FULL = "FULL"
    DEGRADED_NO_VECTOR = "DEGRADED_NO_VECTOR"
    DEGRADED_NO_GRAPH = "DEGRADED_NO_GRAPH"


class RetrievalPurpose(StrEnum):
    QUESTION = "QUESTION"
    CALCULATION = "CALCULATION"
    NOTICE = "NOTICE"


class EvidenceRoute(StrEnum):
    VECTOR = "VECTOR"
    TOPIC = "TOPIC"
    CROSS_REFERENCE = "CROSS_REFERENCE"


class RetrievalDeclineReason(StrEnum):
    NO_ACTIVE_KNOWLEDGE_BASE = "no_active_knowledge_base"
    DATE_OUTSIDE_COVERAGE = "date_outside_coverage"


class QueryLanguage(StrEnum):
    EN = "EN"
    UR = "UR"
    ROMAN_UR = "ROMAN_UR"


class SupportStatus(StrEnum):
    SUPPORTED = "SUPPORTED"
    ESCALATED = "ESCALATED"


class QueryOutcome(StrEnum):
    ANSWERED = "ANSWERED"
    ESCALATED_UNSUPPORTED = "ESCALATED_UNSUPPORTED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    EVIDENCE_ONLY = "EVIDENCE_ONLY"
    DEGRADED_RETRIEVAL = "DEGRADED_RETRIEVAL"
    GENERAL_REPLY = "GENERAL_REPLY"


class CalculationOutcome(StrEnum):
    CALCULATED = "CALCULATED"
    UNEXPLAINED = "UNEXPLAINED"
    DECLINED = "DECLINED"


class ConversationItemKind(StrEnum):
    DOCUMENT = "DOCUMENT"
    TRANSACTION_IMPORT = "TRANSACTION_IMPORT"
    RECONCILIATION_RUN = "RECONCILIATION_RUN"
    TAX_CALCULATION = "TAX_CALCULATION"
