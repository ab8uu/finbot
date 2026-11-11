"""UC-08 step 11 and UC-09 steps 1-3: the report, and one finding side by side.

Simple reads (brief section 2: no orchestrator). The report lists the
findings most severe first and, for every month that was paired, the record
that paid it and how it was recognised. A finding's detail opens the records
it concerns - their narration is decrypted for the owner only, here - and
shows the certificate's side next to them, so the user can judge rather than
trust (UC-09 Qualities). A record deleted since the run is reported missing.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from finbot.application.reconciliation_service import owned_run
from finbot.application.record_access import open_records
from finbot.domain.enums import DocumentType, MatchClass, MatchMethod
from finbot.domain.exceptions import FindingNotFoundError
from finbot.domain.models.reconciliation import DiscrepancyFinding, ReconciliationRun
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.services.reconciliation.matching import CandidateRecord

# The field naming the other party, for each kind of document reconciled.
PARTY_FIELDS = {
    DocumentType.SALARY_CERTIFICATE: "employer_name",
    DocumentType.WITHHOLDING_CERTIFICATE: "withholding_agent_name",
    DocumentType.INVOICE: "seller_name",
}


@dataclass(frozen=True, slots=True)
class PairedMonth:
    """An entry a document expects - a month, a payment, an invoice - and its record."""

    document_id: UUID
    period: str
    record_id: UUID
    record: CandidateRecord | None
    method: MatchMethod
    score: float
    match_class: MatchClass


@dataclass(frozen=True, slots=True)
class RunReport:
    """The run, its findings in review order, and every paired month."""

    run: ReconciliationRun
    findings: tuple[DiscrepancyFinding, ...]
    paired: tuple[PairedMonth, ...]


@dataclass(frozen=True, slots=True)
class CertificateSide:
    """What the document says, beside the records (UC-09 step 3)."""

    document_id: UUID
    document_type: DocumentType
    tax_year: int
    party: str | None


@dataclass(frozen=True, slots=True)
class FindingDetail:
    """One finding with the evidence behind it."""

    finding: DiscrepancyFinding
    run: ReconciliationRun
    records: tuple[CandidateRecord, ...]
    missing_record_ids: tuple[UUID, ...]
    certificate: CertificateSide | None


class ReconciliationQueryService:
    """Reads for the run's owner only."""

    def __init__(self, *, unit_of_work: UnitOfWorkFactory, cipher: IDocumentCipher) -> None:
        """The cipher opens record text for the owner's view."""
        self._unit_of_work = unit_of_work
        self._cipher = cipher

    async def report(self, user_id: UUID, run_id: UUID) -> RunReport:
        """UC-08 step 11; for a run still working, an empty report (the client keeps polling)."""
        async with self._unit_of_work() as unit:
            run = await owned_run(unit, user_id, run_id)
            findings = tuple(await unit.reconciliation.list_findings(run_id))
            selected = [m for m in await unit.reconciliation.list_matches(run_id) if m.selected]
            records = await open_records(
                unit, self._cipher, user_id, (UUID(m.right_ref) for m in selected)
            )
        paired = tuple(
            PairedMonth(
                document_id=UUID(match.left_ref.split(":")[0]),
                period=match.left_ref.split(":", 1)[1],
                record_id=UUID(match.right_ref),
                record=records.get(UUID(match.right_ref)),
                method=match.method,
                score=match.score,
                match_class=match.match_class,
            )
            for match in sorted(selected, key=lambda m: m.left_ref)
        )
        return RunReport(run, findings, paired)

    async def finding(self, user_id: UUID, finding_id: UUID) -> FindingDetail:
        """UC-09 step 3: the records compared, the method and score, and the explanation."""
        async with self._unit_of_work() as unit:
            finding, run = await owned_finding(unit, user_id, finding_id)
            records = await open_records(unit, self._cipher, user_id, finding.record_ids)
            certificate = await _certificate_side(unit, user_id, finding)
        return FindingDetail(
            finding=finding,
            run=run,
            records=tuple(records[r] for r in finding.record_ids if r in records),
            missing_record_ids=tuple(r for r in finding.record_ids if r not in records),
            certificate=certificate,
        )


async def owned_finding(
    unit: IUnitOfWork, user_id: UUID, finding_id: UUID, *, for_update: bool = False
) -> tuple[DiscrepancyFinding, ReconciliationRun]:
    """The user's own finding and its run; anyone else's answers like a missing one."""
    finding = await unit.reconciliation.get_finding(finding_id, for_update=for_update)
    if finding is None:
        raise FindingNotFoundError("no such finding for this user")
    run = await unit.reconciliation.get_run(finding.run_id)
    if run is None or run.user_id != user_id:
        raise FindingNotFoundError("no such finding for this user")
    return finding, run


async def _certificate_side(
    unit: IUnitOfWork, user_id: UUID, finding: DiscrepancyFinding
) -> CertificateSide | None:
    if finding.left_ref is None:
        return None
    document = await unit.documents.get(UUID(finding.left_ref.split(":")[0]))
    if document is None or document.user_id != user_id:
        return None
    party_field = PARTY_FIELDS.get(document.document_type)
    party = next(
        (
            getattr(field.current, "text", None)
            for field in await unit.documents.list_fields(document.document_id)
            if field.field_name == party_field
        ),
        None,
    )
    return CertificateSide(document.document_id, document.document_type, document.tax_year, party)
