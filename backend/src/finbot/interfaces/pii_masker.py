from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class PiiMaskingError(Exception): ...


class PiiType(StrEnum):
    CNIC = "CNIC"
    NTN = "NTN"
    ACCOUNT = "ACCOUNT"
    PHONE = "PHONE"
    EMAIL = "EMAIL"
    ADDRESS = "ADDRESS"
    NAME = "NAME"

    @property
    def placeholder(self) -> str:
        return f"[{self.value}]"


@dataclass(frozen=True, slots=True)
class MaskedSpan:
    start: int
    end: int
    pii_type: PiiType


@dataclass(frozen=True, slots=True)
class MaskedText:
    text: str
    spans: tuple[MaskedSpan, ...]


class IPiiMasker(Protocol):
    def mask(self, text: str) -> MaskedText: ...
