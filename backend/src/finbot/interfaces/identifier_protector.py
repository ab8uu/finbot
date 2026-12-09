from __future__ import annotations

from typing import Protocol


class IIdentifierProtector(Protocol):
    def digest(self, kind: str, canonical_value: str) -> str: ...
