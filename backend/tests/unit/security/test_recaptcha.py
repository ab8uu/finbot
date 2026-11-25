"""reCAPTCHA verification against a stand-in for Google's endpoint."""

from __future__ import annotations

import json

import httpx

from finbot.security.recaptcha import VERIFY_URL, RecaptchaHumanCheck


def _google(verdict: dict[str, object] | None, seen: list[dict[str, str]]) -> httpx.AsyncClient:
    def answer(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == VERIFY_URL
        seen.append(dict(httpx.QueryParams(request.content.decode())))
        if verdict is None:
            return httpx.Response(503)
        return httpx.Response(200, content=json.dumps(verdict))

    return httpx.AsyncClient(transport=httpx.MockTransport(answer))


async def test_a_token_google_confirms_passes_and_the_secret_stays_server_side() -> None:
    seen: list[dict[str, str]] = []
    check = RecaptchaHumanCheck("server-secret", _google({"success": True}, seen))

    assert await check.passed("token-from-browser", "203.0.113.7")
    assert seen == [
        {"secret": "server-secret", "response": "token-from-browser", "remoteip": "203.0.113.7"}
    ]


async def test_a_token_google_rejects_fails() -> None:
    check = RecaptchaHumanCheck("s", _google({"success": False, "error-codes": ["bad"]}, []))

    assert not await check.passed("forged", None)


async def test_no_token_fails_without_asking_google() -> None:
    seen: list[dict[str, str]] = []
    check = RecaptchaHumanCheck("s", _google({"success": True}, seen))

    assert not await check.passed(None, None)
    assert not await check.passed("", None)
    assert not await check.passed("x" * 5000, None)
    assert seen == []


async def test_a_google_outage_lets_people_through() -> None:
    check = RecaptchaHumanCheck("s", _google(None, []))

    assert await check.passed("token", None)
