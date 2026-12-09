from __future__ import annotations

from typing import Protocol


class IHumanCheck(Protocol):
    @property
    def enabled(self) -> bool: ...

    async def passed(self, token: str | None, client_ip: str | None) -> bool: ...


class NoHumanCheck:
    enabled = False

    async def passed(self, token: str | None, client_ip: str | None) -> bool:
        del token, client_ip
        return True
