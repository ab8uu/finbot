"""UC-08 step 3 and its preconditions: what a run may be requested over."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from finbot.application.transaction_import_service import ImportUpload
from finbot.domain.enums import DocumentStatus, JobType, RunStatus
from finbot.domain.exceptions import ConsentRequiredError, FieldValidationError, RunNotFoundError
from finbot.domain.models.reconciliation import Thresholds
from tests.fakes.reconciliation import DEMO_STATEMENT, ReconciliationHarness


async def test_a_run_is_queued_over_sorted_coverage(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    documents = [await m3.confirmed_certificate(user) for _ in range(2)]
    imported = await m3.imported(user)

    run = await m3.runs.request_run(
        user.user_id, documents[::-1], [imported.import_id], Thresholds()
    )

    (job,) = [
        j for j in m3.harness.store.state.jobs.values() if j.job_type is JobType.RECONCILIATION
    ]
    assert (run.status, run.document_ids, job.subject_id, m3.harness.job_queue.runs) == (
        RunStatus.QUEUED,
        tuple(sorted(documents)),
        run.run_id,
        [job.job_id],
    )


@pytest.mark.parametrize(
    ("documents", "reason"), [([], "required"), ([uuid4()], "unknown_document")]
)
async def test_a_run_needs_a_known_certificate(
    m3: ReconciliationHarness, documents: list[UUID], reason: str
) -> None:
    user = await m3.user()
    imported = await m3.imported(user)

    with pytest.raises(FieldValidationError) as raised:
        await m3.runs.request_run(user.user_id, documents, [imported.import_id], Thresholds())

    assert (raised.value.field, raised.value.reasons) == ("document_ids", [reason])


async def test_a_certificate_still_under_review_cannot_be_reconciled(
    m3: ReconciliationHarness,
) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    documents = m3.harness.store.state.documents
    documents[document_id] = replace(documents[document_id], status=DocumentStatus.NEEDS_REVIEW)
    imported = await m3.imported(user)

    with pytest.raises(FieldValidationError, match="document_ids"):
        await m3.runs.request_run(user.user_id, [document_id], [imported.import_id], Thresholds())


async def test_an_import_still_waiting_for_its_mapping_cannot_be_reconciled(
    m3: ReconciliationHarness,
) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    preview = await m3.imports.upload(ImportUpload(user.user_id, "s.csv", DEMO_STATEMENT))

    with pytest.raises(FieldValidationError) as raised:
        await m3.runs.request_run(
            user.user_id, [document_id], [preview.transaction_import.import_id], Thresholds()
        )

    assert raised.value.reasons == ["import_not_finished"]


async def test_another_users_import_cannot_be_reconciled(m3: ReconciliationHarness) -> None:
    owner = await m3.user()
    other = await m3.user("other@example.test")
    imported = await m3.imported(owner)
    document_id = await m3.confirmed_certificate(other)

    with pytest.raises(FieldValidationError, match="import_ids"):
        await m3.runs.request_run(other.user_id, [document_id], [imported.import_id], Thresholds())


async def test_a_run_without_consent_is_refused(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    imported = await m3.imported(user)
    await m3.harness.consent.withdraw(user.user_id, consequences_confirmed=True)

    with pytest.raises(ConsentRequiredError):
        await m3.runs.request_run(user.user_id, [document_id], [imported.import_id], Thresholds())


async def test_another_users_run_is_not_found(m3: ReconciliationHarness) -> None:
    _, run = await m3.demo_run()

    with pytest.raises(RunNotFoundError):
        await m3.runs.get_run(uuid4(), run.run_id)


async def test_the_owner_lists_their_runs(m3: ReconciliationHarness) -> None:
    user, run = await m3.demo_run()

    assert [r.run_id for r in await m3.runs.list_runs(user.user_id)] == [run.run_id]
