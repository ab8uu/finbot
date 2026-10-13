"""Contract for local PII detection and masking (UC-05, brief section 8).

The masker returns the masked copy AND a span map. The masked copy is the
only text any outbound call may receive; the raw text stays in-process for
extraction and reconciliation, which need real identifiers and names.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class PiiMaskingError(Exception):
    """Masking could not complete. A hard stop: text is never forwarded unmasked."""


class PiiType(StrEnum):
    """The placeholders of UC-05 post-condition 1."""

    CNIC = "CNIC"
    NTN = "NTN"
    ACCOUNT = "ACCOUNT"
    PHONE = "PHONE"
    EMAIL = "EMAIL"
    ADDRESS = "ADDRESS"
    NAME = "NAME"

    @property
    def placeholder(self) -> str:
        """The text that replaces a detected span, e.g. ``[CNIC]``."""
        return f"[{self.value}]"


@dataclass(frozen=True, slots=True)
class MaskedSpan:
    """One detected identifier: where it was in the raw text and what kind it is."""

    start: int
    end: int
    pii_type: PiiType


@dataclass(frozen=True, slots=True)
class MaskedText:
    """The outbound-safe copy and the spans that were replaced in the raw text."""

    text: str
    spans: tuple[MaskedSpan, ...]


class IPiiMasker(Protocol):
    """Runs locally; never sends text anywhere."""

    def mask(self, text: str) -> MaskedText:
        """Mask every detected identifier, or raise ``PiiMaskingError``."""
        ...
