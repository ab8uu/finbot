"""UC-07, UC-08 and UC-09 over HTTP: the journey a user takes, and its refusals."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from finbot.domain.enums import DocumentStatus
from finbot.domain.models.transaction import MAX_IMPORT_BYTES
from tests.fakes.reconciliation import DEMO_STATEMENT, ReconciliationHarness
from tests.unit.api.routers.conftest import API, bearer, log_in

IMPORTS = f"{API}/transaction-imports"
RUNS = f"{API}/reconciliation-runs"
FINDINGS = f"{API}/findings"
CSV = {"Content-Type": "text/csv"}


async def _signed_in(client: TestClient, m3: ReconciliationHarness) -> dict[str, str]:
    await m3.user()
    return bearer(log_in(client))


def _upload(client: TestClient, headers: dict[str, str], file: bytes = DEMO_STATEMENT) -> Any:  # noqa: ANN401
    return client.post(
        f"{IMPORTS}?filename=statement.csv", content=file, headers={**headers, **CSV}
    )


async def _imported(client: TestClient, m3: ReconciliationHarness, headers: dict[str, str]) -> str:
    preview = _upload(client, headers).json()
    import_id: str = preview["transaction_import"]["import_id"]
    client.put(f"{IMPORTS}/{import_id}/mapping", json=preview["proposal"], headers=headers)
    await m3.import_runner.run(m3.harness.job_queue.imports[-1])
    return import_id


async def _report(client: TestClient, m3: ReconciliationHarness) -> tuple[dict[str, str], Any]:
    headers = await _signed_in(client, m3)
    user = m3.harness.user_by_email("areeb@example.test")
    document_id = await m3.confirmed_certificate(user)
    import_id = await _imported(client, m3, headers)
    run = client.post(
        RUNS, json={"document_ids": [str(document_id)], "import_ids": [import_id]}, headers=headers
    ).json()
    await m3.run_runner.run(m3.harness.job_queue.runs[-1])
    return headers, client.get(f"{RUNS}/{run['run_id']}", headers=headers).json()


def _finding(report: Any, finding_type: str) -> Any:  # noqa: ANN401
    return next(f for f in report["findings"] if f["finding_type"] == finding_type)


# --- UC-07 ------------------------------------------------------------------------------


async def test_an_upload_answers_with_a_preview_and_a_proposed_mapping(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)

    response = _upload(client, headers)

    body = response.json()
    assert response.status_code == 201
    assert (body["transaction_import"]["status"], len(body["rows"]), body["proposal_source"]) == (
        "AWAITING_MAPPING",
        5,
        "SUGGESTED",
    )
    assert body["proposal"]["columns"]["amount"] == "Amount (PKR)"


async def test_an_unreadable_file_names_its_row_and_column(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)

    response = _upload(client, headers, b"Date,Narration\n01/07/2025,A\n02/07/2025,B,extra\n")

    (error,) = response.json()["errors"]
    assert (response.status_code, response.json()["code"]) == (422, "transactions.unreadable_file")
    assert (error["type"], error["row"], error["column"]) == ("cell_outside_columns", 3, 3)


async def test_a_file_over_the_limit_is_refused(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)

    response = _upload(client, headers, b"x" * (MAX_IMPORT_BYTES + 1))

    assert (response.status_code, response.json()["code"]) == (413, "transactions.file_too_large")


async def test_an_incomplete_mapping_is_refused(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    import_id = _upload(client, headers).json()["transaction_import"]["import_id"]

    response = client.put(
        f"{IMPORTS}/{import_id}/mapping",
        json={"columns": {"date": "Transaction Date"}, "date_format": "DD/MM/YYYY"},
        headers=headers,
    )

    assert (response.status_code, response.json()["errors"][0]["location"]) == (
        422,
        ["body", "mapping.amount"],
    )


async def test_a_confirmed_mapping_starts_the_import(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    preview = _upload(client, headers).json()
    import_id = preview["transaction_import"]["import_id"]

    response = client.put(
        f"{IMPORTS}/{import_id}/mapping", json=preview["proposal"], headers=headers
    )

    assert (response.status_code, response.json()["status"]) == (202, "IMPORTING")


async def test_progress_and_counts_are_polled_on_the_import(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    import_id = await _imported(client, m3, headers)

    body = client.get(f"{IMPORTS}/{import_id}", headers=headers).json()

    assert (body["status"], body["accepted_count"], body["processed_rows"]) == ("IMPORTED", 36, 36)


async def test_rejected_rows_are_downloaded_as_csv(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    preview = _upload(
        client, headers, b"Date,Narration,Amount\n28/07/2025,A,1\n31/02/2025,B,2\n"
    ).json()
    import_id = preview["transaction_import"]["import_id"]
    client.put(f"{IMPORTS}/{import_id}/mapping", json=preview["proposal"], headers=headers)
    await m3.import_runner.run(m3.harness.job_queue.imports[-1])

    response = client.get(f"{IMPORTS}/{import_id}/rejected-rows", headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "31/02/2025,B,2,3,date: invalid_date" in response.content.decode("utf-8-sig")


async def test_another_users_import_is_not_found(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    import_id = _upload(client, headers).json()["transaction_import"]["import_id"]
    await m3.user("other@example.test")
    other = bearer(log_in(client, "other@example.test"))

    assert client.get(f"{IMPORTS}/{import_id}", headers=other).status_code == 404


def test_importing_needs_a_session(client: TestClient) -> None:
    assert (
        client.post(f"{IMPORTS}?filename=s.csv", content=DEMO_STATEMENT, headers=CSV).status_code
        == 401
    )


# --- UC-08 ------------------------------------------------------------------------------


async def test_the_report_carries_the_findings_and_the_paired_months(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    _, report = await _report(client, m3)

    assert (report["run"]["status"], len(report["findings"]), len(report["paired"])) == (
        "COMPLETED",
        3,
        11,
    )
    assert report["all_matched"] is False


async def test_a_run_over_nothing_is_refused(client: TestClient, m3: ReconciliationHarness) -> None:
    headers = await _signed_in(client, m3)

    response = client.post(RUNS, json={"document_ids": [], "import_ids": []}, headers=headers)

    assert response.status_code == 422


async def test_thresholds_that_cannot_classify_are_refused(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers, report = await _report(client, m3)

    response = client.post(
        f"{RUNS}/{report['run']['run_id']}/reruns",
        json={"thresholds": {"match_threshold": 0.5, "probable_threshold": 0.7}},
        headers=headers,
    )

    assert (response.status_code, response.json()["errors"][0]["location"]) == (
        422,
        ["body", "thresholds"],
    )


async def test_a_rerun_with_new_thresholds_is_a_new_run(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers, report = await _report(client, m3)

    response = client.post(
        f"{RUNS}/{report['run']['run_id']}/reruns",
        json={"thresholds": {"match_threshold": 0.9, "probable_threshold": 0.7}},
        headers=headers,
    )

    body = response.json()
    assert response.status_code == 202
    assert (body["run_id"] != report["run"]["run_id"], body["thresholds"]["match_threshold"]) == (
        True,
        0.9,
    )


# --- UC-09 ------------------------------------------------------------------------------


async def test_a_finding_shows_its_records_beside_the_certificate(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers, report = await _report(client, m3)
    finding = _finding(report, "INCONSISTENT_AMOUNT")

    body = client.get(f"{FINDINGS}/{finding['finding_id']}", headers=headers).json()

    assert (body["records"][0]["amount"], body["certificate"]["tax_year"]) == ("251166.00", 2026)
    assert body["finding"]["explanation"].startswith("Potential discrepancy:")


async def test_accepting_needs_a_reason(client: TestClient, m3: ReconciliationHarness) -> None:
    headers, report = await _report(client, m3)
    finding = _finding(report, "MISSING")

    response = client.post(
        f"{FINDINGS}/{finding['finding_id']}/acceptance", json={"reason": ""}, headers=headers
    )

    assert response.status_code == 422


async def test_an_accepted_finding_records_its_reason(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers, report = await _report(client, m3)
    finding = _finding(report, "MISSING")

    response = client.post(
        f"{FINDINGS}/{finding['finding_id']}/acceptance",
        json={"reason": "Unpaid leave in November."},
        headers=headers,
    )

    assert (response.json()["resolution_status"], response.json()["resolution_reason"]) == (
        "ACCEPTED",
        "Unpaid leave in November.",
    )


async def test_an_escalated_finding_carries_its_case_summary(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers, report = await _report(client, m3)
    finding = _finding(report, "DUPLICATE")

    response = client.post(f"{FINDINGS}/{finding['finding_id']}/escalation", headers=headers)

    body = response.json()
    assert (body["resolution_status"], body["case_summary"]["finding_type"]) == (
        "ESCALATED",
        "DUPLICATE",
    )


async def test_a_second_decision_is_a_conflict(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers, report = await _report(client, m3)
    finding = _finding(report, "DUPLICATE")
    client.post(f"{FINDINGS}/{finding['finding_id']}/escalation", headers=headers)

    response = client.post(f"{FINDINGS}/{finding['finding_id']}/escalation", headers=headers)

    assert (response.status_code, response.json()["code"]) == (409, "finding.invalid_state")


async def test_correcting_the_record_resolves_the_finding(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers, report = await _report(client, m3)
    finding = _finding(report, "INCONSISTENT_AMOUNT")

    response = client.post(
        f"{FINDINGS}/{finding['finding_id']}/resolution",
        json={"record_id": finding["record_ids"][0], "amount": "261166.00"},
        headers=headers,
    )

    assert (response.status_code, response.json()["resolution_status"]) == (200, "RESOLVED")


async def test_another_users_finding_is_not_found(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    _, report = await _report(client, m3)
    finding = _finding(report, "MISSING")
    await m3.user("other@example.test")
    other = bearer(log_in(client, "other@example.test"))

    assert client.get(f"{FINDINGS}/{finding['finding_id']}", headers=other).status_code == 404


async def test_reconciliation_flows_never_log_record_content(
    client: TestClient, m3: ReconciliationHarness, capsys: pytest.CaptureFixture[str]
) -> None:
    headers, report = await _report(client, m3)
    finding = _finding(report, "INCONSISTENT_AMOUNT")
    client.get(f"{FINDINGS}/{finding['finding_id']}", headers=headers)
    client.post(f"{FINDINGS}/{finding['finding_id']}/escalation", headers=headers)

    logs = capsys.readouterr().out
    assert "request_completed" in logs
    for content in ("ZARNAB", "SALARY CREDIT", "CITY POWER", "251,166", "251166", "statement.csv"):
        assert content not in logs


# --- FR-DOC-01: a scanned statement's rows become records ---------------------------------

STATEMENT_ROWS = {
    "bank_name": "MERIDIAN BANK LIMITED",
    "opening_balance": "50000.00",
    "transactions.001.date": "2025-07-05",
    "transactions.001.description": "ELECTRICITY BILL PAYMENT",
    "transactions.001.debit": "14250.00",
    "transactions.001.balance": "35750.00",
    "transactions.002.date": "2025-07-28",
    "transactions.002.description": "SALARY CREDIT ZARNAB TEXTILE MILLS PVT LTD",
    "transactions.002.credit": "261166.00",
    "transactions.002.balance": "296916.00",
}


async def test_a_confirmed_statement_is_imported_as_records(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    user = m3.harness.user_by_email("areeb@example.test")
    document_id = await m3.confirmed_statement(user, STATEMENT_ROWS)

    preview = client.post(f"{IMPORTS}/from-document/{document_id}", headers=headers)

    body = preview.json()
    assert preview.status_code == 201
    assert body["rows"] == [
        ["2025-07-05", "ELECTRICITY BILL PAYMENT", "-14250.00", "35750.00"],
        ["2025-07-28", "SALARY CREDIT ZARNAB TEXTILE MILLS PVT LTD", "261166.00", "296916.00"],
    ]
    assert body["proposal"]["columns"] == {
        "date": "Date",
        "description": "Description",
        "amount": "Amount",
    }
    import_id = body["transaction_import"]["import_id"]
    client.put(f"{IMPORTS}/{import_id}/mapping", json=body["proposal"], headers=headers)
    await m3.import_runner.run(m3.harness.job_queue.imports[-1])
    imported = client.get(f"{IMPORTS}/{import_id}", headers=headers).json()
    assert (imported["status"], imported["accepted_count"]) == ("IMPORTED", 2)


async def test_an_unconfirmed_statement_or_another_document_cannot_be_imported(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    user = m3.harness.user_by_email("areeb@example.test")
    unconfirmed = await m3.confirmed_statement(
        user, STATEMENT_ROWS, status=DocumentStatus.NEEDS_REVIEW
    )
    certificate = await m3.confirmed_certificate(user)

    waiting = client.post(f"{IMPORTS}/from-document/{unconfirmed}", headers=headers)
    wrong_kind = client.post(f"{IMPORTS}/from-document/{certificate}", headers=headers)

    assert (waiting.status_code, waiting.json()["code"]) == (409, "document.invalid_state")
    assert wrong_kind.status_code == 422
