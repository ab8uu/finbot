"""Contract for handing recorded jobs to the background worker.

The ``jobs`` table is the source of truth; the queue only schedules. Enqueuing
is idempotent by job id, so a job can safely be re-enqueued after a restart.
"""

from __future__ import annotations

from typing import Protocol
from uuid import UUID


class IJobQueue(Protocol):
    """Schedules work recorded in the ``jobs`` table."""

    async def enqueue_document_ingestion(self, job_id: UUID) -> None:
        """Ask the worker to run the ingestion job ``job_id``."""
        ...

    async def enqueue_transaction_import(self, job_id: UUID) -> None:
        """Ask the worker to store an import's rows (UC-07 steps 5-7)."""
        ...

    async def enqueue_reconciliation(self, job_id: UUID) -> None:
        """Ask the worker to run a reconciliation (UC-08 steps 4-9)."""
        ...
