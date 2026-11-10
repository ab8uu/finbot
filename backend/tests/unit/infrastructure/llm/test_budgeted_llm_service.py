"""Prepaid credit: every reply is priced, and calls stop once the budget is spent."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from finbot.infrastructure.llm.budgeted_llm_service import SONNET_5_5, BudgetedLlmService
from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError


class Fixed:
    def __init__(self, input_tokens: int, output_tokens: int) -> None:
        self.calls = 0
        self._usage = (input_tokens, output_tokens)

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        self.calls += 1
        return LlmResponse("x" * 30, "m", None, *self._usage)


async def _ask(service: BudgetedLlmService) -> LlmResponse:
    return await service.complete("p" * 300, max_tokens=10, temperature=0.0)


def test_sonnet_prices_a_reply_by_its_tokens() -> None:
    assert SONNET_5_5.cost(1_000_000, 100_000) == Decimal(3)


async def test_spend_is_recorded_and_kept_across_restarts(tmp_path: Path) -> None:
    ledger = tmp_path / "spend.json"
    await _ask(BudgetedLlmService(Fixed(5_000, 1_000), SONNET_5_5, Decimal(1), ledger))

    again = BudgetedLlmService(Fixed(5_000, 1_000), SONNET_5_5, Decimal(1), ledger)

    assert again.spent == Decimal("0.02")


async def test_calls_stop_once_the_budget_is_spent(tmp_path: Path) -> None:
    inner = Fixed(100_000, 10_000)
    service = BudgetedLlmService(inner, SONNET_5_5, Decimal("0.5"), tmp_path / "s.json")

    for _ in range(2):
        await _ask(service)
    with pytest.raises(LlmUnavailableError, match="budget"):
        await _ask(service)

    assert inner.calls == 2


async def test_a_reply_without_usage_is_counted_high_not_free(tmp_path: Path) -> None:
    service = BudgetedLlmService(Fixed(0, 0), SONNET_5_5, Decimal(1), tmp_path / "s.json")

    await _ask(service)

    assert service.spent > 0
