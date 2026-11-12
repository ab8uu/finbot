"""Prometheus metrics for the API and the worker (M6: operations).

Labels are only ever a route *template*, a method, a status code, a job's
event name, an outcome or a model id: never a path with ids in it, a query
string, a user or any document text, so a metric can no more carry personal
data than a log line can (brief section 8).

The API serves ``/metrics`` outside ``/api``; Caddy routes only ``/api/*``
to the API, so the endpoint is reachable from inside the compose network
(where Prometheus scrapes it) and never from the internet. The worker
serves its own on ``FINBOT_WORKER_METRICS_PORT``.
"""

from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

HTTP_REQUESTS = Counter(
    "finbot_http_requests_total", "HTTP requests answered.", ["method", "route", "status"]
)
HTTP_SECONDS = Histogram(
    "finbot_http_request_seconds",
    "Time to answer an HTTP request.",
    ["method", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
JOBS = Counter("finbot_jobs_total", "Background job attempts, by outcome.", ["job", "outcome"])
JOB_SECONDS = Histogram(
    "finbot_job_seconds",
    "Time one background job attempt took.",
    ["job"],
    # A tax question's target is 20 s (NFR-03); OCR of a long scan can take minutes.
    buckets=(1, 2.5, 5, 10, 15, 20, 30, 60, 120, 300),
)
LLM_CALLS = Counter("finbot_llm_calls_total", "Language-model replies received.", ["model"])
LLM_SPENT_USD = Gauge("finbot_llm_spent_usd", "Prepaid model credit spent so far.")
LLM_BUDGET_USD = Gauge("finbot_llm_budget_usd", "Prepaid model credit FinBot may spend.")
UNMATCHED_ROUTE = "unmatched"


def exposition() -> tuple[bytes, str]:
    """The current metrics in Prometheus' text format, and its content type."""
    return generate_latest(), CONTENT_TYPE_LATEST
