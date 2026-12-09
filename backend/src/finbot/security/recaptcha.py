from __future__ import annotations

import httpx
import structlog

VERIFY_URL = "https://www.google.com/recaptcha/api/siteverify"
TIMEOUT_SECONDS = 5.0
MAX_TOKEN_LENGTH = 4096

_logger = structlog.get_logger(__name__)


class RecaptchaHumanCheck:
    enabled = True

    def __init__(self, secret_key: str, client: httpx.AsyncClient | None = None) -> None:
        self._secret = secret_key
        self._client = client

    async def passed(self, token: str | None, client_ip: str | None) -> bool:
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
