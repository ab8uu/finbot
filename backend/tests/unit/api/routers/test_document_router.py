"""UC-04 and UC-06 over HTTP."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from finbot.domain.models.document import MAX_UPLOAD_BYTES
from tests.fakes.harness import Harness
from tests.fakes.ingestion import SCAN, pipeline_for
from tests.unit.api.routers.conftest import API, bearer, log_in
from tests.unit.services.document_intelligence.images import encoded, text_page

DOCUMENTS = f"{API}/documents"
UPLOAD = f"{DOCUMENTS}?document_type=SALARY_CERTIFICATE&tax_year=2026"
PDF = {"Content-Type": "application/pdf"}


async def _signed_in(client: TestClient, harness: Harness) -> dict[str, str]:
    await harness.register_with_consent()
    return bearer(log_in(client))


async def _processed(client: TestClient, harness: Harness) -> tuple[dict[str, str], str]:
    headers = await _signed_in(client, harness)
    response = client.post(UPLOAD, content=SCAN, headers={**headers, **PDF})
    pipeline = pipeline_for(harness)
    await pipeline.runner.run(pipeline.job_id())
    return headers, response.json()["document_id"]


# --- UC-04 upload ------------------------------------------------------------------------


async def test_an_upload_is_accepted_for_processing(client: TestClient, harness: Harness) -> None:
    headers = await _signed_in(client, harness)

    response = client.post(UPLOAD, content=SCAN, headers={**headers, **PDF})

    body = response.json()
    assert response.status_code == 202
    assert (body["status"], body["document_type"], body["tax_year"]) == (
        "UPLOADED",
        "SALARY_CERTIFICATE",
        2026,
    )
    assert len(harness.job_queue.enqueued) == 1


async def test_uploading_needs_consent(client: TestClient, harness: Harness) -> None:
    await harness.register_verified()
    headers = bearer(log_in(client))

    response = client.post(UPLOAD, content=SCAN, headers={**headers, **PDF})

    assert (response.status_code, response.json()["code"]) == (403, "consent.required")


def test_uploading_needs_a_session(client: TestClient) -> None:
    assert client.post(UPLOAD, content=SCAN, headers=PDF).status_code == 401


async def test_a_file_over_ten_megabytes_is_refused(client: TestClient, harness: Harness) -> None:
    headers = await _signed_in(client, harness)

    response = client.post(UPLOAD, content=b"0" * (MAX_UPLOAD_BYTES + 1), headers=headers)

    assert (response.status_code, response.json()["code"]) == (413, "document.file_too_large")


async def test_a_file_that_is_not_a_document_is_refused(
    client: TestClient, harness: Harness
) -> None:
    headers = await _signed_in(client, harness)

    response = client.post(UPLOAD, content=b"MZ an executable", headers=headers)

    assert (response.status_code, response.json()["code"]) == (422, "document.unsupported_file")


@pytest.mark.parametrize(
    "query",
    [
        "document_type=BANK_STATEMENT&tax_year=2026",
        "document_type=SALARY_CERTIFICATE&tax_year=1990",
    ],
    ids=["unsupported-type", "tax-year-out-of-range"],
)
async def test_invalid_upload_choices_are_refused(
    client: TestClient, harness: Harness, query: str
) -> None:
    headers = await _signed_in(client, harness)

    response = client.post(f"{DOCUMENTS}?{query}", content=SCAN, headers={**headers, **PDF})

    assert response.status_code == 422


async def test_uploads_are_throttled_per_client(client: TestClient, harness: Harness) -> None:
    headers = await _signed_in(client, harness)
    png = encoded(text_page(), "PNG")
    for _ in range(20):
        client.post(UPLOAD, content=png, headers=headers)

    response = client.post(UPLOAD, content=png, headers=headers)

    assert (response.status_code, response.json()["code"]) == (429, "rate_limit.exceeded")


# --- Reading ---------------------------------------------------------------------------


async def test_the_list_shows_the_users_documents(client: TestClient, harness: Harness) -> None:
    headers, document_id = await _processed(client, harness)

    response = client.get(DOCUMENTS, headers=headers)

    assert [(d["document_id"], d["status"]) for d in response.json()] == [
        (document_id, "NEEDS_REVIEW")
    ]


async def test_the_detail_flags_the_smudged_total(client: TestClient, harness: Harness) -> None:
    headers, document_id = await _processed(client, harness)

    response = client.get(f"{DOCUMENTS}/{document_id}", headers=headers)

    fields = {field["name"]: field for field in response.json()["fields"]}
    assert [name for name, field in fields.items() if field["flagged"]] == ["total_tax_deducted"]
    assert fields["total_tax_deducted"]["source_region"]["page"] == 1


async def test_identifiers_are_never_sent_in_full(client: TestClient, harness: Harness) -> None:
    headers, document_id = await _processed(client, harness)

    response = client.get(f"{DOCUMENTS}/{document_id}", headers=headers)

    cnic = next(f for f in response.json()["fields"] if f["name"] == "employee_cnic")
    assert cnic["original"] == {"text": None, "last_four": "92-5"}
    for identifier in ("03520-7718492-5", "0718492-6", "PK00ZZZB0000001234567890"):
        assert identifier not in response.text


async def test_a_page_is_served_as_an_uncached_png(client: TestClient, harness: Harness) -> None:
    headers, document_id = await _processed(client, harness)

    response = client.get(f"{DOCUMENTS}/{document_id}/pages/1", headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "no-store"


async def test_another_users_document_is_not_found(client: TestClient, harness: Harness) -> None:
    _, document_id = await _processed(client, harness)
    await harness.register_with_consent("other@example.test")
    other = bearer(log_in(client, "other@example.test"))

    response = client.get(f"{DOCUMENTS}/{document_id}", headers=other)

    assert (response.status_code, response.json()["code"]) == (404, "document.not_found")


# --- UC-06 review ------------------------------------------------------------------------


async def test_a_value_can_be_checked_without_saving(client: TestClient, harness: Harness) -> None:
    headers, document_id = await _processed(client, harness)

    response = client.post(
        f"{DOCUMENTS}/{document_id}/field-checks",
        json={"field_name": "total_tax_deducted", "value": "466,000"},
        headers=headers,
    )

    assert response.json() == {
        "field_name": "total_tax_deducted",
        "canonical": "466000.00",
        "issues": [],
    }


async def test_confirming_with_a_correction_extracts_the_document(
    client: TestClient, harness: Harness
) -> None:
    headers, document_id = await _processed(client, harness)

    response = client.post(
        f"{DOCUMENTS}/{document_id}/confirmation",
        json={"corrections": {"total_tax_deducted": "466,000"}},
        headers=headers,
    )

    assert (response.status_code, response.json()["status"]) == (200, "EXTRACTED")


async def test_an_invalid_correction_is_refused_on_its_field(
    client: TestClient, harness: Harness
) -> None:
    headers, document_id = await _processed(client, harness)

    response = client.post(
        f"{DOCUMENTS}/{document_id}/confirmation",
        json={"corrections": {"issue_date": "31-02-2026"}},
        headers=headers,
    )

    assert response.status_code == 422
    assert response.json()["errors"] == [
        {"location": ["body", "issue_date"], "message": "invalid_date", "type": "invalid_date"}
    ]


async def test_a_document_still_processing_cannot_be_confirmed(
    client: TestClient, harness: Harness
) -> None:
    headers = await _signed_in(client, harness)
    document_id = client.post(UPLOAD, content=SCAN, headers={**headers, **PDF}).json()[
        "document_id"
    ]

    response = client.post(
        f"{DOCUMENTS}/{document_id}/confirmation", json={"corrections": {}}, headers=headers
    )

    assert (response.status_code, response.json()["code"]) == (409, "document.invalid_state")


async def test_a_discarded_document_is_gone(client: TestClient, harness: Harness) -> None:
    headers, document_id = await _processed(client, harness)

    deleted = client.delete(f"{DOCUMENTS}/{document_id}", headers=headers)

    assert deleted.status_code == 204
    assert client.get(f"{DOCUMENTS}/{document_id}", headers=headers).status_code == 404


async def test_document_flows_never_log_personal_data(
    client: TestClient, harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    headers, document_id = await _processed(client, harness)
    client.get(f"{DOCUMENTS}/{document_id}", headers=headers)
    client.post(
        f"{DOCUMENTS}/{document_id}/confirmation",
        json={"corrections": {"employee_cnic": "03520-7718492-5"}},
        headers=headers,
    )

    logs = capsys.readouterr().out
    assert "request_completed" in logs
    for secret in ("03520-7718492-5", "7718492", "Areeb Nawaz", "PK00ZZZB"):
        assert secret not in logs
