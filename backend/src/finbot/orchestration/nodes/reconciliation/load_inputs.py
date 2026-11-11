"""Node: UC-08 steps 4-5, gather the run's documents and records and block them.

Only confirmed documents (state Extracted) and finished imports take part;
one that was discarded or withdrawn since the run was requested ends the run,
because a report over part of what the user chose would mislead. Record text
is decrypted in batches of 5,000 (E3.4) into memory for this run only.
"""

from __future__ import annotations

from itertools import batched
from uuid import UUID

from finbot.domain.enums import DocumentStatus, DocumentType, ImportStatus
from finbot.domain.models.extracted_field import PlainValue
from finbot.domain.models.reconciliation import ReconciliationRun
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork
from finbot.orchestration.nodes.reconciliation.dependencies import (
    ReconciliationDependencies,
    RunInputsGoneError,
)
from finbot.orchestration.reconciliation_state import ReconciliationState
from finbot.services.reconciliation.alignment import align_sources
from finbot.services.reconciliation.certificate_figures import (
    CertificateFigures,
    certificate_figures,
)
from finbot.services.reconciliation.document_figures import DocumentFigures, document_figures
from finbot.services.reconciliation.matching import CandidateRecord, candidate_pairs
from finbot.services.reconciliation.record_crypto import RecordSealer

RUN_BATCH_RECORDS = 5_000


class LoadInputs:
    """Start the run, then load and block everything it compares."""

    def __init__(self, dependencies: ReconciliationDependencies) -> None:
        """Dependencies are shared by every run."""
        self._deps = dependencies

    async def __call__(self, state: ReconciliationState) -> ReconciliationState:
        """Documents, decrypted records and the candidate pairs between them."""
        run = await self._deps.start_run(state["run_id"])
        async with self._deps.unit_of_work() as unit:
            documents = tuple([await _document(unit, run, d) for d in run.document_ids])
            keys = {i: await _import_key(unit, run, i) for i in run.import_ids}
            stored = await unit.transactions.list_records(run.import_ids)
        cipher = self._deps.cipher
        sealers = {i: RecordSealer(cipher, cipher.unwrap(wrapped)) for i, wrapped in keys.items()}
        records: list[CandidateRecord] = []
        for batch in batched(stored, RUN_BATCH_RECORDS):
            records.extend(sealers[record.import_id].open(record) for record in batch)
        aligned = align_sources(records)
        entries = [entry for document in documents for entry in document.entries()]
        return {
            "user_id": run.user_id,
            "thresholds": run.thresholds,
            "documents": documents,
            "records": aligned.records,
            "aligned_count": aligned.aligned_count,
            "pairs": candidate_pairs(entries, aligned.records),
        }


async def _document(
    unit: IUnitOfWork, run: ReconciliationRun, document_id: UUID
) -> CertificateFigures | DocumentFigures:
    document = await unit.documents.get(document_id)
    if (
        document is None
        or document.user_id != run.user_id
        or document.status is not DocumentStatus.EXTRACTED
    ):
        raise RunInputsGoneError(str(document_id))
    values = {
        field.field_name: field.current.text
        for field in await unit.documents.list_fields(document.document_id)
        if isinstance(field.current, PlainValue)
    }
    if document.document_type is DocumentType.SALARY_CERTIFICATE:
        return certificate_figures(document.document_id, document.tax_year, values)
    return document_figures(document.document_type, document.document_id, document.tax_year, values)


async def _import_key(unit: IUnitOfWork, run: ReconciliationRun, import_id: UUID) -> bytes:
    """The wrapped key of a finished import of the run's owner."""
    found = await unit.transactions.get_import(import_id)
    if (
        found is None
        or found.user_id != run.user_id
        or found.status is not ImportStatus.IMPORTED
        or found.wrapped_data_key is None
    ):
        raise RunInputsGoneError(str(import_id))
    return found.wrapped_data_key
