"""UC-10 and UC-11 over HTTP: asking, polling, calculating, and what a response may carry."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from finbot.api.schemas.tax import DISCLAIMER
from tests.fakes.harness import Harness
from tests.fakes.llm import answers_reply, draft_reply, verdicts_reply
from tests.fakes.reasoning import ReasoningHarness
from tests.unit.api.routers.conftest import API, bearer, log_in
from tests.unit.services.retrieval.knowledge_base import loaded_stores

QUESTIONS = f"{API}/tax-questions"
CALCULATIONS = f"{API}/tax-calculations"
WHO = "Who deducts the tax on my salary?"
WEIGHTS = {"ITO2001-S149-1-SALARY-WITHHOLDING": 0.6, "salary_withholding": 0.5}
ANSWER = "Your employer deducts it when paying your salary."


@pytest.fixture
async def m5(harness: Harness) -> ReasoningHarness:
    return ReasoningHarness(harness, await loaded_stores())


async def _signed_in(client: TestClient, m5: ReasoningHarness) -> dict[str, str]:
    await m5.harness.register_verified()
    return bearer(log_in(client))


def _supported(m5: ReasoningHarness, *, consistent: bool = True) -> None:
    m5.llm.queue("answer", draft_reply(ANSWER, ("Employers deduct it.", ["E1"], "Who deducts?")))
    m5.llm.queue("answers", answers_reply("The employer."))
    m5.llm.queue("verdicts", verdicts_reply(consistent))


async def _asked(
    client: TestClient, m5: ReasoningHarness, headers: dict[str, str], **body: object
) -> Any:  # noqa: ANN401
    asked = client.post(QUESTIONS, json={"question": WHO, **body}, headers=headers)
    assert asked.status_code == 202, asked.text
    await m5.run_question()
    return client.get(f"{QUESTIONS}/{asked.json()['query_id']}", headers=headers).json()


async def test_a_question_is_accepted_at_once_and_holds_nothing_readable_yet(
    client: TestClient, m5: ReasoningHarness
) -> None:
    headers = await _signed_in(client, m5)

    response = client.post(QUESTIONS, json={"question": WHO, "tax_year": 2026}, headers=headers)

    body = response.json()
    assert (response.status_code, body["status"], body["question"], body["answer"]) == (
        202,
        "QUEUED",
        None,
        None,
    )
    assert body["disclaimer"] == DISCLAIMER


async def test_a_supported_answer_comes_with_citations_confidence_and_its_date(
    client: TestClient, m5: ReasoningHarness
) -> None:
    headers = await _signed_in(client, m5)
    m5.stores.ask(WHO, WEIGHTS)
    _supported(m5)

    body = await _asked(client, m5, headers, tax_year=2026)

    assert (body["outcome"], body["support_status"], body["answer"], body["confidence"]) == (
        "ANSWERED",
        "SUPPORTED",
        ANSWER,
        1.0,
    )
    assert (body["effective_date"], body["effective_date_source"]) == (
        "2026-06-30",
        "SELECTED_TAX_YEAR",
    )
    (citation,) = body["citations"]
    assert citation["source_url"].startswith("https://")
    assert body["evidence"] == []
    listed = client.get(QUESTIONS, headers=headers).json()
    assert [q["query_id"] for q in listed] == [body["query_id"]]
    conversation = client.get(
        f"{API}/tax-conversations/{body['conversation_id']}", headers=headers
    ).json()
    assert [q["answer"] for q in conversation] == [ANSWER]


async def test_an_escalated_question_shows_the_evidence_and_case_summary_never_the_draft(
    client: TestClient, m5: ReasoningHarness
) -> None:
    headers = await _signed_in(client, m5)
    m5.stores.ask(WHO, WEIGHTS)
    _supported(m5, consistent=False)

    body = await _asked(client, m5, headers)

    assert (body["outcome"], body["support_status"], body["answer"]) == (
        "ESCALATED_UNSUPPORTED",
        "ESCALATED",
        None,
    )
    assert ANSWER not in str(body)
    assert body["citations"] == []
    assert body["evidence"]
    assert body["case_summary"]["reason"] == "claims_not_supported"


async def test_a_greeting_shows_its_general_reply_with_no_law_and_no_verdict(
    client: TestClient, m5: ReasoningHarness
) -> None:
    headers = await _signed_in(client, m5)

    # Answered when asked: no worker run, no model call.
    asked = client.post(QUESTIONS, json={"question": "hello"}, headers=headers).json()
    body = client.get(f"{QUESTIONS}/{asked['query_id']}", headers=headers).json()

    assert (body["status"], body["outcome"], body["support_status"]) == (
        "COMPLETED",
        "GENERAL_REPLY",
        None,
    )
    assert body["answer"].startswith("Hello! I'm FinBot.")
    assert m5.llm.prompts == []
    assert (body["citations"], body["evidence"], body["case_summary"]) == ([], [], None)


async def test_a_question_asking_for_a_figure_offers_the_calculation(
    client: TestClient, m5: ReasoningHarness
) -> None:
    headers = await _signed_in(client, m5)
    text = "How much tax will I pay on my salary in tax year 2026?"
    m5.stores.ask(text, {"ITO2001-SCH1-P1-DIV1-CL2-TY2026": 0.6})
    m5.llm.unavailable = True

    asked = client.post(QUESTIONS, json={"question": text}, headers=headers).json()
    await m5.run_question()
    body = client.get(f"{QUESTIONS}/{asked['query_id']}", headers=headers).json()

    assert body["outcome"] == "EVIDENCE_ONLY"
    assert body["calculation_offer"] == {"rule_id": "salary_tax", "tax_year": 2026}


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"question": "  "}, "question"),
        ({"question": "x" * 1001}, "question"),
        ({"question": ""}, "question"),
        ({"question": "\u200b\u200b"}, "question"),
        ({"question": None}, "question"),
        ({"question": WHO, "tax_year": 1999}, "tax_year"),
        ({"question": WHO, "conversation_id": "00000000-0000-4000-8000-000000000001"}, None),
    ],
)
async def test_a_bad_question_is_refused_with_a_field_error(
    client: TestClient, m5: ReasoningHarness, body: dict[str, Any], field: str | None
) -> None:
    headers = await _signed_in(client, m5)

    response = client.post(QUESTIONS, json=body, headers=headers)

    assert response.status_code == 422
    errors = response.json()["errors"]
    if field is not None:
        assert errors[0]["location"][-1] == field


async def test_questions_are_throttled_per_user(harness: Harness, m5: ReasoningHarness) -> None:
    from finbot.api.account_services import RateLimit  # noqa: PLC0415
    from finbot.main import create_app  # noqa: PLC0415
    from tests.conftest import make_test_settings  # noqa: PLC0415

    app = create_app(
        make_test_settings(),
        health_probes=[],
        account_services=harness.account_services(),
        document_services=harness.document_services(),
        reconciliation_services=harness.reconciliation_services(),
        tax_services=harness.tax_services(RateLimit(attempts=1, window_seconds=60)),
        admin_services=harness.admin_services(),
    )
    with TestClient(app, raise_server_exceptions=False) as client:
        headers = await _signed_in(client, m5)
        first = client.post(QUESTIONS, json={"question": WHO}, headers=headers)
        second = client.post(QUESTIONS, json={"question": WHO}, headers=headers)

    assert (first.status_code, second.status_code) == (202, 429)


async def test_another_users_question_answers_404(client: TestClient, m5: ReasoningHarness) -> None:
    headers = await _signed_in(client, m5)
    asked = client.post(QUESTIONS, json={"question": WHO}, headers=headers).json()
    await m5.harness.register_verified("other@example.test")
    other = bearer(log_in(client, "other@example.test"))

    assert client.get(f"{QUESTIONS}/{asked['query_id']}", headers=other).status_code == 404
    assert (
        client.get(f"{API}/tax-conversations/{asked['conversation_id']}", headers=other).status_code
        == 404
    )


async def test_the_calculation_types_list_the_tested_years_and_inputs(
    client: TestClient, m5: ReasoningHarness
) -> None:
    headers = await _signed_in(client, m5)

    (kind,) = client.get(f"{API}/tax-calculation-types?tax_year=2026", headers=headers).json()

    assert (kind["rule_id"], kind["tax_years"], kind["prefill_document_id"]) == (
        "salary_tax",
        [2023, 2024, 2025, 2026, 2027],
        None,
    )
    assert [i["name"] for i in kind["inputs"]] == [
        "taxable_income",
        "salary_exceeds_75_percent",
        "tax_already_deducted",
    ]


async def test_a_calculation_returns_the_rules_figure_steps_and_citations(
    client: TestClient, m5: ReasoningHarness
) -> None:
    headers = await _signed_in(client, m5)
    m5.llm.unavailable = True

    requested = client.post(
        CALCULATIONS,
        json={"tax_year": 2027, "taxable_income": "3600000", "salary_exceeds_75_percent": True},
        headers=headers,
    )
    assert requested.status_code == 202
    await m5.calculation_runner.run(m5.harness.job_queue.calculations[-1])
    body = client.get(
        f"{CALCULATIONS}/{requested.json()['calculation_id']}", headers=headers
    ).json()

    assert (body["outcome"], body["result"], body["rule_version"], body["explanation"]) == (
        "UNEXPLAINED",
        "416000.00",
        "ty2027_v1",
        None,
    )
    assert body["steps"][-1] == {"description": "Income tax for the year", "amount": "416000.00"}
    assert len(body["citations"]) == 2
    assert [c["calculation_id"] for c in client.get(CALCULATIONS, headers=headers).json()] == [
        body["calculation_id"]
    ]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"taxable_income": "-1"}, "taxable_income"),
        ({"taxable_income": "1.234"}, "taxable_income"),
        ({"taxable_income": "abc"}, "taxable_income"),
        ({"tax_already_deducted": "-3"}, "tax_already_deducted"),
        ({"tax_year": 1990}, "tax_year"),
        ({"taxable_income": "NaN"}, "taxable_income"),
        ({"taxable_income": "Infinity"}, "taxable_income"),
        ({"taxable_income": "1" + "0" * 40}, "taxable_income"),
        ({"taxable_income": ""}, "taxable_income"),
        ({"taxable_income": None}, "taxable_income"),
        ({"salary_exceeds_75_percent": "maybe"}, "salary_exceeds_75_percent"),
        ({"rule_id": "../../etc"}, "rule_id"),
    ],
)
async def test_an_invalid_input_is_refused_next_to_its_field(
    client: TestClient, m5: ReasoningHarness, changes: dict[str, Any], field: str
) -> None:
    headers = await _signed_in(client, m5)
    body = {"tax_year": 2026, "taxable_income": "1", "salary_exceeds_75_percent": True, **changes}

    response = client.post(CALCULATIONS, json=body, headers=headers)

    assert response.status_code == 422
    assert response.json()["errors"][0]["location"][-1] == field


async def test_another_users_calculation_answers_404(
    client: TestClient, m5: ReasoningHarness
) -> None:
    headers = await _signed_in(client, m5)
    requested = client.post(
        CALCULATIONS,
        json={"tax_year": 2026, "taxable_income": "1", "salary_exceeds_75_percent": True},
        headers=headers,
    ).json()
    await m5.harness.register_verified("other@example.test")
    other = bearer(log_in(client, "other@example.test"))

    response = client.get(f"{CALCULATIONS}/{requested['calculation_id']}", headers=other)

    assert response.status_code == 404
