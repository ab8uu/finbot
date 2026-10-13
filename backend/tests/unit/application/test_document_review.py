"""UC-06 review and confirmation, the owner's view of a document, and UC-03 withdrawal."""

from __future__ import annotations

import io
from dataclasses import replace

import pytest
from PIL import Image

from finbot.domain.enums import AuditAction, DocumentStatus, JobStatus
from finbot.domain.exceptions import (
    ConfirmationBlockedError,
    DocumentNotFoundError,
    FieldValidationError,
    InvalidDocumentStateError,
)
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import IssueSeverity, PlainValue, ValidationIssue
from finbot.domain.models.job import CANCELLED_BY_CONSENT_WITHDRAWAL
from tests.fakes.harness import Harness
from tests.fakes.ingestion import pipeline_for


async def _processed(harness: Harness) -> FinancialDocument:
    pipeline = pipeline_for(harness)
    document = await pipeline.upload()
    await pipeline.runner.run(pipeline.job_id())
    return pipeline.document(document.document_id)


# --- What the owner sees -------------------------------------------------------------


async def test_the_owner_sees_values_names_and_only_the_end_of_identifiers(
    harness: Harness,
) -> None:
    document = await _processed(harness)

    detail = await harness.document_queries.get_detail(document.user_id, document.document_id)

    fields = {field.name: field for field in detail.fields}
    assert fields["total_gross_salary"].original is not None
    assert fields["total_gross_salary"].original.text == "3600000.00"
    assert fields["employee_name"].original is not None
    assert fields["employee_name"].original.text == "Areeb Nawaz Khokhar"
    cnic = fields["employee_cnic"].original
    assert cnic is not None
    assert (cnic.text, cnic.last_four) == (None, "92-5")


async def test_the_smudged_total_is_shown_flagged(harness: Harness) -> None:
    document = await _processed(harness)

    detail = await harness.document_queries.get_detail(document.user_id, document.document_id)

    assert [field.name for field in detail.fields if field.flagged] == ["total_tax_deducted"]


async def test_the_list_shows_only_the_users_own_documents(harness: Harness) -> None:
    document = await _processed(harness)
    other = await harness.register_with_consent("other@example.test")

    mine = await harness.document_queries.list_documents(document.user_id)
    theirs = await harness.document_queries.list_documents(other.user_id)

    assert ([d.document_id for d in mine], theirs) == ([document.document_id], [])


async def test_someone_elses_document_reads_as_not_found(harness: Harness) -> None:
    document = await _processed(harness)
    other = await harness.register_with_consent("other@example.test")

    with pytest.raises(DocumentNotFoundError):
        await harness.document_queries.get_detail(other.user_id, document.document_id)


async def test_a_page_is_served_as_a_png_for_the_side_by_side_view(harness: Harness) -> None:
    document = await _processed(harness)

    png = await harness.document_queries.page_image(document.user_id, document.document_id, 1)

    image = Image.open(io.BytesIO(png))
    assert (image.format, image.size) == ("PNG", (1191, 1684))


async def test_a_page_that_does_not_exist_is_not_found(harness: Harness) -> None:
    document = await _processed(harness)

    with pytest.raises(DocumentNotFoundError):
        await harness.document_queries.page_image(document.user_id, document.document_id, 2)


# --- UC-06 -----------------------------------------------------------------------------


async def test_checking_a_value_saves_nothing(harness: Harness) -> None:
    document = await _processed(harness)
    before = list(harness.store.state.fields[document.document_id])

    checked = await harness.document_review.check_value(
        document.user_id, document.document_id, "total_tax_deducted", "Rs. 466,000/-"
    )

    assert (checked.canonical, checked.issues) == ("466000.00", ())
    assert harness.store.state.fields[document.document_id] == before


async def test_checking_reports_why_a_value_is_refused(harness: Harness) -> None:
    document = await _processed(harness)

    checked = await harness.document_review.check_value(
        document.user_id, document.document_id, "employee_cnic", "03520-77"
    )

    assert (checked.canonical, [i.code for i in checked.issues]) == (None, ["invalid_cnic"])


async def test_confirming_moves_the_document_to_extracted(harness: Harness) -> None:
    document = await _processed(harness)

    confirmed = await harness.document_review.confirm(document.user_id, document.document_id, {})

    assert confirmed.status is DocumentStatus.EXTRACTED
    fields = harness.store.state.fields[document.document_id]
    assert all(field.is_confirmed for field in fields)


async def test_a_correction_is_kept_beside_the_value_read(harness: Harness) -> None:
    document = await _processed(harness)

    await harness.document_review.confirm(
        document.user_id, document.document_id, {"total_tax_deducted": "466,000"}
    )

    total = next(
        f
        for f in harness.store.state.fields[document.document_id]
        if f.field_name == "total_tax_deducted"
    )
    assert (total.original, total.corrected) == (
        PlainValue("466000.00"),
        PlainValue("466000.00"),
    )


async def test_a_correction_that_breaks_the_totals_is_warned_about_not_blocked(
    harness: Harness,
) -> None:
    document = await _processed(harness)

    await harness.document_review.confirm(
        document.user_id, document.document_id, {"total_tax_deducted": "500,000"}
    )

    total = next(
        f
        for f in harness.store.state.fields[document.document_id]
        if f.field_name == "total_tax_deducted"
    )
    assert [issue.code for issue in total.issues] == ["monthly_sum_mismatch"]


async def test_an_invalid_correction_is_refused_and_nothing_is_saved(harness: Harness) -> None:
    document = await _processed(harness)
    before = list(harness.store.state.fields[document.document_id])

    with pytest.raises(FieldValidationError) as raised:
        await harness.document_review.confirm(
            document.user_id, document.document_id, {"issue_date": "31-02-2026"}
        )

    assert (raised.value.field, raised.value.reasons) == ("issue_date", ["invalid_date"])
    assert harness.store.state.fields[document.document_id] == before


async def test_a_missing_value_blocks_confirmation_until_supplied(harness: Harness) -> None:
    document = await _processed(harness)
    fields = harness.store.state.fields[document.document_id]
    index = next(i for i, f in enumerate(fields) if f.field_name == "issue_date")
    fields[index] = replace(
        fields[index], original=None, issues=(ValidationIssue("missing", IssueSeverity.ERROR),)
    )

    with pytest.raises(ConfirmationBlockedError, match="issue_date"):
        await harness.document_review.confirm(document.user_id, document.document_id, {})

    await harness.document_review.confirm(
        document.user_id, document.document_id, {"issue_date": "15-07-2026"}
    )


async def test_an_unknown_field_cannot_be_corrected(harness: Harness) -> None:
    document = await _processed(harness)

    with pytest.raises(FieldValidationError):
        await harness.document_review.confirm(
            document.user_id, document.document_id, {"favourite_colour": "blue"}
        )


async def test_a_document_still_processing_cannot_be_confirmed(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    document = await pipeline.upload()

    with pytest.raises(InvalidDocumentStateError):
        await harness.document_review.confirm(document.user_id, document.document_id, {})


async def test_confirmation_and_corrections_are_audited_without_values(harness: Harness) -> None:
    document = await _processed(harness)

    await harness.document_review.confirm(
        document.user_id, document.document_id, {"total_tax_deducted": "466,000"}
    )

    entries = harness.store.state.audit[-2:]
    assert [e.action for e in entries] == [
        AuditAction.DOCUMENT_FIELD_CORRECTED,
        AuditAction.DOCUMENT_CONFIRMED,
    ]
    assert "466" not in str([e.details for e in entries])


# --- UC-03 A2.3 ------------------------------------------------------------------------


async def test_withdrawing_consent_discards_every_document(harness: Harness) -> None:
    document = await _processed(harness)

    await harness.consent.withdraw(document.user_id, consequences_confirmed=True)

    stored = harness.store.state.documents[document.document_id]
    assert (stored.status, stored.wrapped_data_key) == (DocumentStatus.DISCARDED, None)
    assert document.document_id not in harness.store.state.fields
    assert harness.blobs.blobs == {}


async def test_withdrawal_cancels_pending_ingestion(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    document = await pipeline.upload()

    await harness.consent.withdraw(document.user_id, consequences_confirmed=True)

    job = harness.store.state.jobs[pipeline.job_id()]
    assert (job.status, job.last_error) == (JobStatus.FAILED, CANCELLED_BY_CONSENT_WITHDRAWAL)


async def test_the_withdrawal_dialog_counts_the_documents_affected(harness: Harness) -> None:
    document = await _processed(harness)

    impact = await harness.consent.describe_withdrawal(document.user_id)

    assert impact.affected_records == {"documents": 1}
