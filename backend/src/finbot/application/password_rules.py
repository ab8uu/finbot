"""Every check a new password must pass, in one place for registration, reset and change."""

from __future__ import annotations

from finbot.domain.password_policy import find_password_violations
from finbot.interfaces.password_screen import IPasswordScreen


async def password_problems(
    screen: IPasswordScreen, password: str, *, email: str, full_name: str
) -> list[str]:
    """The domain's fixed rules first; only a password that passes them is screened.

    Screening a password that is already refused would only spend a breach lookup
    and repeat the same advice.
    """
    fixed = [violation.value for violation in find_password_violations(password, email, full_name)]
    if fixed:
        return fixed
    return await screen.screen(password, user_inputs=[email, full_name])
