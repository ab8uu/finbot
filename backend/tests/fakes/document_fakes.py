"""In-memory stand-ins for the blob store and the job queue."""

from __future__ import annotations

from uuid import UUID

from finbot.domain.exceptions import ServiceUnavailableError
from finbot.interfaces.blob_store import BlobNotFoundError


class InMemoryBlobStore:
    """Blobs in a dictionary; ``put`` can be made to fail like a full disk."""

    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}
        self.fails_on_put = False

    async def put(self, ref: str, data: bytes) -> None:
        if self.fails_on_put:
            raise OSError("simulated storage failure")
        self.blobs[ref] = data

    async def get(self, ref: str) -> bytes:
        try:
            return self.blobs[ref]
        except KeyError as error:
            raise BlobNotFoundError(ref) from error

    async def delete(self, ref: str) -> None:
        self.blobs.pop(ref, None)


class RecordingJobQueue:
    """Records what was scheduled; can simulate an unreachable queue."""

    def __init__(self) -> None:
        self.enqueued: list[UUID] = []
        self.imports: list[UUID] = []
        self.runs: list[UUID] = []
        self.questions: list[UUID] = []
        self.calculations: list[UUID] = []
        self.is_unavailable = False

    async def enqueue_document_ingestion(self, job_id: UUID) -> None:
        self._check()
        self.enqueued.append(job_id)

    async def enqueue_transaction_import(self, job_id: UUID) -> None:
        self._check()
        self.imports.append(job_id)

    async def enqueue_reconciliation(self, job_id: UUID) -> None:
        self._check()
        self.runs.append(job_id)

    async def enqueue_tax_question(self, job_id: UUID) -> None:
        self._check()
        self.questions.append(job_id)

    async def enqueue_tax_calculation(self, job_id: UUID) -> None:
        self._check()
        self.calculations.append(job_id)

    def _check(self) -> None:
        if self.is_unavailable:
            raise ServiceUnavailableError("simulated queue outage")
