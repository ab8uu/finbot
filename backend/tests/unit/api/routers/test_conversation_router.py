"""The chat's conversations over HTTP: start, link work, list, and nobody else's."""

from __future__ import annotations

from fastapi.testclient import TestClient

from finbot.domain.enums import DocumentType
from tests.fakes.reconciliation import ReconciliationHarness
from tests.unit.api.routers.conftest import API, bearer, log_in

CONVERSATIONS = f"{API}/conversations"


async def _signed_in(client: TestClient, m3: ReconciliationHarness) -> dict[str, str]:
    await m3.user()
    return bearer(log_in(client))


async def test_a_chat_can_begin_with_a_document_and_shows_it_again(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    user = m3.harness.user_by_email("areeb@example.test")
    document_id = await m3.confirmed_certificate(user)

    started = client.post(CONVERSATIONS, headers=headers)
    conversation_id = started.json()["conversation_id"]
    linked = client.post(
        f"{CONVERSATIONS}/{conversation_id}/items",
        json={"kind": "DOCUMENT", "subject_id": str(document_id)},
        headers=headers,
    )
    again = client.post(
        f"{CONVERSATIONS}/{conversation_id}/items",
        json={"kind": "DOCUMENT", "subject_id": str(document_id)},
        headers=headers,
    )
    items = client.get(f"{CONVERSATIONS}/{conversation_id}/items", headers=headers).json()

    assert (started.status_code, linked.status_code, again.status_code) == (201, 201, 201)
    assert [(i["kind"], i["subject_id"]) for i in items] == [("DOCUMENT", str(document_id))]
    history = client.get(CONVERSATIONS, headers=headers).json()
    assert [(c["conversation_id"], c["title"]) for c in history] == [
        (conversation_id, "Document review")
    ]
    questions = client.get(f"{API}/tax-conversations/{conversation_id}", headers=headers)
    assert (questions.status_code, questions.json()) == (200, [])


async def test_an_item_can_be_removed_from_a_chat_and_the_document_stays(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    user = m3.harness.user_by_email("areeb@example.test")
    document_id = await m3.confirmed_certificate(user)
    conversation_id = client.post(CONVERSATIONS, headers=headers).json()["conversation_id"]
    item = client.post(
        f"{CONVERSATIONS}/{conversation_id}/items",
        json={"kind": "DOCUMENT", "subject_id": str(document_id)},
        headers=headers,
    ).json()

    link = f"{CONVERSATIONS}/{conversation_id}/items/{item['item_id']}"
    removed = client.delete(link, headers=headers)
    again = client.delete(link, headers=headers)

    assert (removed.status_code, again.status_code) == (204, 404)
    assert client.get(f"{CONVERSATIONS}/{conversation_id}/items", headers=headers).json() == []
    assert client.get(f"{API}/documents/{document_id}", headers=headers).status_code == 200


async def test_someone_elses_document_cannot_be_linked(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    stranger = await m3.user("someone@example.test")
    theirs = await m3.confirmed_document(stranger, DocumentType.INVOICE, {"total_amount": "1.00"})
    conversation_id = client.post(CONVERSATIONS, headers=headers).json()["conversation_id"]

    refused = client.post(
        f"{CONVERSATIONS}/{conversation_id}/items",
        json={"kind": "DOCUMENT", "subject_id": str(theirs)},
        headers=headers,
    )

    assert (refused.status_code, refused.json()["code"]) == (422, "request.validation_failed")


async def test_someone_elses_conversation_answers_like_a_missing_one(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    mine = client.post(CONVERSATIONS, headers=headers).json()["conversation_id"]
    await m3.user("other@example.test")
    other = bearer(log_in(client, "other@example.test"))

    assert client.get(f"{CONVERSATIONS}/{mine}/items", headers=other).status_code == 404


async def test_a_question_asked_in_a_started_chat_belongs_to_it(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    conversation_id = client.post(CONVERSATIONS, headers=headers).json()["conversation_id"]

    asked = client.post(
        f"{API}/tax-questions",
        json={"question": "Who deducts my tax?", "conversation_id": conversation_id},
        headers=headers,
    )

    assert asked.status_code == 202
    assert asked.json()["conversation_id"] == conversation_id
    assert len(client.get(CONVERSATIONS, headers=headers).json()) == 1


async def test_an_unknown_conversation_is_refused_for_a_question(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)

    asked = client.post(
        f"{API}/tax-questions",
        json={
            "question": "Who deducts my tax?",
            "conversation_id": "00000000-0000-4000-8000-000000000000",
        },
        headers=headers,
    )

    assert asked.status_code == 422


async def test_a_chat_can_be_renamed_and_keeps_its_new_title(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    conversation_id = client.post(CONVERSATIONS, headers=headers).json()["conversation_id"]

    renamed = client.patch(
        f"{CONVERSATIONS}/{conversation_id}", json={"title": "  My   2026 return "}, headers=headers
    )
    blank = client.patch(
        f"{CONVERSATIONS}/{conversation_id}", json={"title": "   "}, headers=headers
    )

    assert (renamed.status_code, renamed.json()["title"]) == (200, "My 2026 return")
    assert blank.status_code == 422
    history = client.get(CONVERSATIONS, headers=headers).json()
    assert [c["title"] for c in history] == ["My 2026 return"]


async def test_a_deleted_chat_is_gone_but_its_document_stays(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    user = m3.harness.user_by_email("areeb@example.test")
    document_id = await m3.confirmed_certificate(user)
    conversation_id = client.post(CONVERSATIONS, headers=headers).json()["conversation_id"]
    client.post(
        f"{CONVERSATIONS}/{conversation_id}/items",
        json={"kind": "DOCUMENT", "subject_id": str(document_id)},
        headers=headers,
    )

    deleted = client.delete(f"{CONVERSATIONS}/{conversation_id}", headers=headers)
    again = client.delete(f"{CONVERSATIONS}/{conversation_id}", headers=headers)

    assert (deleted.status_code, again.status_code) == (204, 404)
    assert client.get(CONVERSATIONS, headers=headers).json() == []
    assert client.get(f"{API}/documents/{document_id}", headers=headers).status_code == 200


async def test_someone_elses_chat_cannot_be_renamed_or_deleted(
    client: TestClient, m3: ReconciliationHarness
) -> None:
    headers = await _signed_in(client, m3)
    theirs = client.post(CONVERSATIONS, headers=headers).json()["conversation_id"]
    await m3.user("other@example.test")
    other = bearer(log_in(client, "other@example.test"))

    renamed = client.patch(f"{CONVERSATIONS}/{theirs}", json={"title": "Mine"}, headers=other)
    deleted = client.delete(f"{CONVERSATIONS}/{theirs}", headers=other)

    assert (renamed.status_code, deleted.status_code) == (404, 404)
