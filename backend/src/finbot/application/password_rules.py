from __future__ import annotations

from finbot.domain.password_policy import find_password_violations
from finbot.interfaces.password_screen import IPasswordScreen


async def password_problems(
    screen: IPasswordScreen, password: str, *, email: str, full_name: str
) -> list[str]:
    fixed = [violation.value for violation in find_password_violations(password, email, full_name)]
    if fixed:
        return fixed
    return await screen.screen(password, user_inputs=[email, full_name])
