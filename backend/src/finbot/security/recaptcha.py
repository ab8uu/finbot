"""Google reCAPTCHA v2 ("I'm not a robot") verification.

The browser shows the box and sends the token it receives with the sign-up or
sign-in form; the server asks Google whether the token is genuine, unused and
recent. The secret key never leaves the server. Google sees the visitor's IP
address and browser details when the box loads (the privacy policy says so).

If Google cannot be reached, the request is let through and the outage logged:
an outage must not lock everyone out, and sign-in still has rate limits and
lockout behind it.
"""

from __future__ import annotations

import httpx
import structlog

VERIFY_URL = "https://www.google.com/recaptcha/api/siteverify"
TIMEOUT_SECONDS = 5.0
MAX_TOKEN_LENGTH = 4096

_logger = structlog.get_logger(__name__)


class RecaptchaHumanCheck:
    """The HTTP client is injectable so tests never reach the network."""

    enabled = True

    def __init__(self, secret_key: str, client: httpx.AsyncClient | None = None) -> None:
        """``secret_key`` is the reCAPTCHA secret from the Google admin console."""
        self._secret = secret_key
        self._client = client

    async def passed(self, token: str | None, client_ip: str | None) -> bool:
        """True when Google confirms the token; also true (logged) if Google is down."""
        if not token or len(token) > MAX_TOKEN_LENGTH:
            return False
        form = {"secret": self._secret, "response": token}
        if client_ip:
            form["remoteip"] = client_ip
        client = self._client or httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
        try:
            response = await client.post(VERIFY_URL, data=form)
            response.raise_for_status()
            verdict = response.json()
        except (httpx.HTTPError, ValueError) as error:
            _logger.warning("recaptcha_unavailable", reason=type(error).__name__)
            return True
        finally:
            if self._client is None:
                await client.aclose()
        if not verdict.get("success"):
            _logger.info("recaptcha_failed", codes=verdict.get("error-codes", []))
            return False
        return True
