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
    buckets=(1, 2.5, 5, 10, 15, 20, 30, 60, 120, 300),
)
LLM_CALLS = Counter("finbot_llm_calls_total", "Language-model replies received.", ["model"])
LLM_SPENT_USD = Gauge("finbot_llm_spent_usd", "Prepaid model credit spent so far.")
LLM_BUDGET_USD = Gauge("finbot_llm_budget_usd", "Prepaid model credit FinBot may spend.")
UNMATCHED_ROUTE = "unmatched"


def exposition() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
