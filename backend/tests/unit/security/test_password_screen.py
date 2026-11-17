"""Password screening: guessability and known breaches, without the network."""

from __future__ import annotations

import hashlib

import httpx

from finbot.domain.password_policy import PasswordViolation, find_password_violations
from finbot.security.password_screen import PasswordScreen

STRONG = "Tangerine-Falcon-42 river"


def _pwned(password: str, count: int) -> httpx.MockTransport:
    digest = hashlib.sha1(password.encode(), usedforsecurity=False).hexdigest().upper()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith(digest[:5])
        assert digest[5:] not in str(request.url)
        return httpx.Response(
            200, text=f"0000000000000000000000000000000000A:3\n{digest[5:]}:{count}"
        )

    return httpx.MockTransport(handler)


async def test_any_hard_to_guess_password_passes_and_dressed_up_guesses_fail() -> None:
    screen = PasswordScreen(check_breaches=False)

    assert await screen.screen("Kp7#vQ2mX9", user_inputs=[]) == []
    assert await screen.screen("my sunflower garden", user_inputs=[]) == []
    assert await screen.screen("Lahore@2024!", user_inputs=[]) == []
    for guessable in ("sunflower22", "Islamabad1947", "Ali12345678", "hello@world", "Kp7#vQ2m"):
        assert await screen.screen(guessable, user_inputs=[]) == ["too_weak"]


async def test_a_strong_passphrase_passes() -> None:
    assert await PasswordScreen(check_breaches=False).screen(STRONG, user_inputs=[]) == []


async def test_a_long_but_guessable_password_is_too_weak() -> None:
    screen = PasswordScreen(check_breaches=False)

    assert await screen.screen("Password1234!", user_inputs=[]) == ["too_weak"]
    assert await screen.screen("qwerty123456", user_inputs=[]) == ["too_weak"]


async def test_a_breached_password_is_refused_and_only_a_hash_prefix_is_sent() -> None:
    client = httpx.AsyncClient(transport=_pwned(STRONG, 12))

    found = await PasswordScreen(check_breaches=True, client=client).screen(STRONG, user_inputs=[])

    assert found == ["breached"]


async def test_a_padding_entry_with_count_zero_is_not_a_breach() -> None:
    client = httpx.AsyncClient(transport=_pwned(STRONG, 0))

    assert (
        await PasswordScreen(check_breaches=True, client=client).screen(STRONG, user_inputs=[])
        == []
    )


async def test_an_unreachable_breach_service_does_not_block_the_password() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(down))

    assert (
        await PasswordScreen(check_breaches=True, client=client).screen(STRONG, user_inputs=[])
        == []
    )


def test_the_policy_refuses_the_users_own_name() -> None:
    assert PasswordViolation.CONTAINS_NAME in find_password_violations(
        "my-name-is-khokhar-ok", "user@example.test", "Areeb Khokhar"
    )
    assert find_password_violations("Ali-went-to-Lahore-42", "user@example.test", "Ali Raza") == []
