from __future__ import annotations

from fastapi import Response

from finbot.api.account_services import RefreshCookiePolicy

REFRESH_COOKIE_NAME = "finbot_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"


def set_refresh_cookie(response: Response, token: str, policy: RefreshCookiePolicy) -> None:
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        token,
        max_age=policy.max_age_seconds,
        path=REFRESH_COOKIE_PATH,
        secure=policy.secure,
        httponly=True,
        samesite="strict",
    )


def clear_refresh_cookie(response: Response, policy: RefreshCookiePolicy) -> None:
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        secure=policy.secure,
        httponly=True,
        samesite="strict",
    )
