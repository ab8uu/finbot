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
    """Recorded in the audit trail only - the client always sees one generic failure."""

    UNKNOWN_ACCOUNT = "unknown_account"
    WRONG_PASSWORD = "wrong_password"
    ACCOUNT_LOCKED = "account_locked"
    ACCOUNT_SUSPENDED = "account_suspended"


class DocumentType(StrEnum):
    """Document kinds FinBot can read (FR-DOC-01; ``domain.document_kinds``)."""

    SALARY_CERTIFICATE = "SALARY_CERTIFICATE"
    WITHHOLDING_CERTIFICATE = "WITHHOLDING_CERTIFICATE"
    INVOICE = "INVOICE"
    BANK_STATEMENT = "BANK_STATEMENT"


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
    TRANSACTION_IMPORT = "TRANSACTION_IMPORT"
    RECONCILIATION = "RECONCILIATION"
    TAX_QUERY = "TAX_QUERY"
    TAX_CALCULATION = "TAX_CALCULATION"


class JobStatus(StrEnum):
    """Brief section 7. A job cancelled by consent withdrawal is FAILED with that reason."""

    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class ImportFileFormat(StrEnum):
    """The record files UC-07 accepts."""

    CSV = "CSV"
    XLSX = "XLSX"
    JSON = "JSON"


class ImportStatus(StrEnum):
    """A transaction import from upload to stored records (UC-07).

    AWAITING_MAPPING  uploaded and previewed; the user has not confirmed a mapping
    IMPORTING         mapping confirmed; the worker is storing rows in batches
    IMPORTED          finished; accepted rows are records, rejected rows are reported
    FAILED            the file could not be imported after its retries
    EXPIRED           left unmapped too long; the uploaded file was deleted
    CANCELLED         stopped by consent withdrawal (UC-03 A2.3)
    """

    AWAITING_MAPPING = "AWAITING_MAPPING"
    IMPORTING = "IMPORTING"
    IMPORTED = "IMPORTED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class RecordField(StrEnum):
    """The system fields a file's columns map onto (UC-07 step 3)."""

    DATE = "date"
    DESCRIPTION = "description"
    AMOUNT = "amount"
    CATEGORY = "category"
    COUNTERPARTY = "counterparty"
    REFERENCE = "reference"


REQUIRED_RECORD_FIELDS = frozenset({RecordField.DATE, RecordField.DESCRIPTION, RecordField.AMOUNT})


class MappingSource(StrEnum):
    """Where a proposed mapping came from (UC-07 step 3 and A1.3)."""

    SUGGESTED = "SUGGESTED"
    PREVIOUS_IMPORT = "PREVIOUS_IMPORT"


class DateFormat(StrEnum):
    """Date layouts a record file may use; the user confirms one with the mapping."""

    DAY_MONTH_YEAR = "DD/MM/YYYY"
    MONTH_DAY_YEAR = "MM/DD/YYYY"
    YEAR_MONTH_DAY = "YYYY-MM-DD"
    DAY_MONTH_NAME_YEAR = "DD-MMM-YYYY"


class RunStatus(StrEnum):
    """A reconciliation run (UC-08); the client polls it."""

    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class MatchMethod(StrEnum):
    """Which matcher produced a pair's score (UC-08 post-condition 1)."""

    EXACT = "EXACT"
    FUZZY = "FUZZY"
    SEMANTIC = "SEMANTIC"


class MatchClass(StrEnum):
    """UC-08 step 7."""

    MATCHED = "MATCHED"
    PROBABLE = "PROBABLE"
    UNMATCHED = "UNMATCHED"


class FindingType(StrEnum):
    """The discrepancy classes of FR-REC-03."""

    MISSING = "MISSING"
    DUPLICATE = "DUPLICATE"
    INCONSISTENT_AMOUNT = "INCONSISTENT_AMOUNT"
    TAX_FIELD_MISMATCH = "TAX_FIELD_MISMATCH"
    UNUSUAL_PATTERN = "UNUSUAL_PATTERN"


class Severity(StrEnum):
    """How much a finding matters; findings are listed most severe first (UC-09 step 1)."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ResolutionStatus(StrEnum):
    """UC-09 post-condition 1. ESCALATED stores a case summary only (brief section 1)."""

    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    ACCEPTED = "ACCEPTED"
    ESCALATED = "ESCALATED"


class KnowledgeBaseStatus(StrEnum):
    """A published knowledge-base version (SRS class diagram, KnowledgeBaseVersion).

    DRAFT     being written to the vector index and the graph; never retrieved from
    ACTIVE    the one version retrieval reads (UC-12 pre-condition 1)
    RETIRED   replaced by a newer version; kept so past evidence stays traceable
    """

    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    RETIRED = "RETIRED"


class EffectiveDateSource(StrEnum):
    """Which of UC-12 A1.1's four rules resolved the effective date, in priority order."""

    TRANSACTION_DATE = "TRANSACTION_DATE"
    SELECTED_TAX_YEAR = "SELECTED_TAX_YEAR"
    DOCUMENT_TAX_YEAR = "DOCUMENT_TAX_YEAR"
    CURRENT_TAX_YEAR = "CURRENT_TAX_YEAR"


class RetrievalMode(StrEnum):
    """How evidence was found (UC-12 E2.3 and E3.4); stored so it can be said later."""

    FULL = "FULL"
    DEGRADED_NO_VECTOR = "DEGRADED_NO_VECTOR"
    DEGRADED_NO_GRAPH = "DEGRADED_NO_GRAPH"


class RetrievalPurpose(StrEnum):
    """The use case that included UC-12."""

    QUESTION = "QUESTION"
    CALCULATION = "CALCULATION"
    NOTICE = "NOTICE"


class EvidenceRoute(StrEnum):
    """Why a provision is in an evidence set.

    VECTOR           its text is semantically close to the question (low level)
    TOPIC            it belongs to a topic the question is about (high level)
    CROSS_REFERENCE  a retrieved provision cites it (graph traversal, UC-12 step 4)
    """

    VECTOR = "VECTOR"
    TOPIC = "TOPIC"
    CROSS_REFERENCE = "CROSS_REFERENCE"


class RetrievalDeclineReason(StrEnum):
    """UC-12 E4.1: why no knowledge-base version can answer for the effective date."""

    NO_ACTIVE_KNOWLEDGE_BASE = "no_active_knowledge_base"
    DATE_OUTSIDE_COVERAGE = "date_outside_coverage"


class QueryLanguage(StrEnum):
    """The language a question was asked in (UC-10 step 1); the answer is written in it."""

    EN = "EN"
    UR = "UR"
    ROMAN_UR = "ROMAN_UR"


class SupportStatus(StrEnum):
    """The verification verdict (rule R3). Binary: there is no "shown with a warning"."""

    SUPPORTED = "SUPPORTED"
    ESCALATED = "ESCALATED"


class QueryOutcome(StrEnum):
    """What the user actually received (UC-10 post-condition 2) - not the verdict.

    ANSWERED               a verified answer with citations
    ESCALATED_UNSUPPORTED  verification failed: evidence and a case summary, no answer (A2.6)
    OUT_OF_SCOPE           no relevant law, or none for the date: escalation offered (E1.3)
    EVIDENCE_ONLY          the language model was unavailable: evidence, no explanation (E2.4)
    DEGRADED_RETRIEVAL     a verified answer found while a store was down (UC-12 E2.3, E3.4)
    GENERAL_REPLY          not a tax-law question (a greeting, general knowledge): a short
                           general reply, never shown as verified and carrying no tax figures
    """

    ANSWERED = "ANSWERED"
    ESCALATED_UNSUPPORTED = "ESCALATED_UNSUPPORTED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    EVIDENCE_ONLY = "EVIDENCE_ONLY"
    DEGRADED_RETRIEVAL = "DEGRADED_RETRIEVAL"
    GENERAL_REPLY = "GENERAL_REPLY"


class CalculationOutcome(StrEnum):
    """What a calculation request produced (UC-11).

    CALCULATED   the rule's result with its steps, citations and a verified explanation
    UNEXPLAINED  the rule's result with its steps and citations; the explanation was not
                 verified or the model was unavailable, so none is shown (R3)
    DECLINED     no tested rule covers the scenario, or its law was not in force (E1.3)
    """

    CALCULATED = "CALCULATED"
    UNEXPLAINED = "UNEXPLAINED"
    DECLINED = "DECLINED"


class ConversationItemKind(StrEnum):
    """What a conversation can hold besides questions: the work done from its chat box."""

    DOCUMENT = "DOCUMENT"
    TRANSACTION_IMPORT = "TRANSACTION_IMPORT"
    RECONCILIATION_RUN = "RECONCILIATION_RUN"
    TAX_CALCULATION = "TAX_CALCULATION"
