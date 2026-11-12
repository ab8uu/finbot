"""M6 monitoring: what /metrics exposes, and that no label can carry personal data."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from finbot.jobs.tasks.runner_task import run_once
from finbot.orchestration.job_records import RunOutcome, RunResult


class FinishedRunner:
    async def run(self, job_id: UUID) -> RunResult:
        return RunResult(RunOutcome.FINISHED)


def test_metrics_are_served_in_prometheus_format(client: TestClient) -> None:
    client.get("/api/v1/health/live")

    response = client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert 'finbot_http_requests_total{method="GET",route="/api/v1/health/live",status="200"}' in (
        response.text
    )


def test_a_path_with_an_id_is_labelled_by_its_route_template(client: TestClient) -> None:
    document_id = uuid4()
    client.get(f"/api/v1/documents/{document_id}?secret=value")

    text = client.get("/metrics").text

    assert 'route="/api/v1/documents/{document_id}"' in text
    assert str(document_id) not in text
    assert "secret" not in text


def test_metrics_are_not_part_of_the_public_api(client: TestClient) -> None:
    paths = client.get("/api/v1/openapi.json").json()["paths"]

    assert "/metrics" not in paths


async def test_each_job_attempt_is_counted_with_its_outcome(client: TestClient) -> None:
    await run_once(FinishedRunner(), str(uuid4()), "metrics_test_job")

    text = client.get("/metrics").text

    assert 'finbot_jobs_total{job="metrics_test_job",outcome="finished"} 1.0' in text
    assert 'finbot_job_seconds_count{job="metrics_test_job"} 1.0' in text
