from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class IPasswordScreen(Protocol):
    async def screen(self, password: str, *, user_inputs: Sequence[str]) -> list[str]: ...
