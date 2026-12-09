from __future__ import annotations

import json
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import structlog

from finbot.infrastructure.metrics import LLM_BUDGET_USD, LLM_CALLS, LLM_SPENT_USD
from finbot.interfaces.llm_service import ILlmService, LlmResponse, LlmUnavailableError

MILLION = Decimal(1_000_000)

_logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Prices:
    input_per_million: Decimal
    output_per_million: Decimal

    def cost(self, input_tokens: int, output_tokens: int) -> Decimal:
        return (
            Decimal(input_tokens) * self.input_per_million
            + Decimal(output_tokens) * self.output_per_million
        ) / MILLION


SONNET_5_5 = Prices(Decimal(2), Decimal(10))


class BudgetedLlmService:
    def __init__(
        self,
        inner: ILlmService,
        prices: Prices,
        budget: Decimal,
        ledger: Path,
        *,
        purpose: str = "app",
    ) -> None:
        self._purpose = purpose
        self._inner = inner
        self._prices = prices
        self._budget = budget
        self._ledger = ledger
        self._lock = threading.Lock()

    @property
    def spent(self) -> Decimal:
        if not self._ledger.exists():
            return Decimal(0)
        return Decimal(json.loads(self._ledger.read_text(encoding="utf-8"))["spent_usd"])

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        if self.spent >= self._budget:
            _logger.error("llm_budget_exhausted", budget_usd=str(self._budget))
            raise LlmUnavailableError("the language-model budget is used up")
        response = await self._inner.complete(
            prompt, max_tokens=max_tokens, temperature=temperature, response_schema=response_schema
        )
        used_in, used_out = response.input_tokens, response.output_tokens
        if not used_in and not used_out:
            used_in, used_out = len(prompt) // 3 + 1, len(response.text) // 3 + 1
        cost = self._prices.cost(used_in, used_out)
        self._record(cost)
        LLM_CALLS.labels(response.model).inc()
        self._log_call(response.model, used_in, used_out, cost)
        return response

    def _log_call(self, model: str, input_tokens: int, output_tokens: int, cost: Decimal) -> None:
        line = {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "purpose": self._purpose,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": str(cost),
        }
        with (
            self._lock,
            self._ledger.with_suffix(".calls.jsonl").open("a", encoding="utf-8") as out,
        ):
            out.write(json.dumps(line) + "\n")

    def _record(self, cost: Decimal) -> None:
        with self._lock:
            spent = self.spent + cost
            self._ledger.parent.mkdir(parents=True, exist_ok=True)
            self._ledger.write_text(
                json.dumps({"spent_usd": str(spent), "budget_usd": str(self._budget)}),
                encoding="utf-8",
            )
        LLM_SPENT_USD.set(float(spent))
        LLM_BUDGET_USD.set(float(self._budget))
        _logger.info(
            "llm_spend", cost_usd=str(cost.quantize(Decimal("0.0001"))), spent_usd=str(spent)
        )
