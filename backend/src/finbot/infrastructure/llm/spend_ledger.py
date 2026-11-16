"""ISpendLedger over the files BudgetedLlmService writes.

``<ledger>`` holds the running total and the budget; ``<ledger>.calls.jsonl``
holds one line per call. The API reads them for the admin dashboard; only the
worker writes them. A missing file means nothing has been spent yet.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterator, Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any


class FileSpendLedger:
    """Reads the ledger afresh on every call, so the dashboard is never stale."""

    def __init__(self, ledger: Path, budget_usd: float) -> None:
        """``budget_usd`` is shown until the worker has written the ledger."""
        self._ledger = ledger
        self._budget = budget_usd

    def spent_and_budget(self) -> tuple[float, float]:
        """Dollars spent so far and the budget FinBot stops at."""
        if not self._ledger.exists():
            return 0.0, self._budget
        data = json.loads(self._ledger.read_text(encoding="utf-8"))
        return float(data["spent_usd"]), float(data.get("budget_usd", self._budget))

    def by_purpose(self) -> Mapping[str, float]:
        """Dollars per purpose (app, evaluation, recording, demo)."""
        totals: dict[str, float] = defaultdict(float)
        for call in self._calls():
            totals[str(call.get("purpose", "app"))] += float(call["cost_usd"])
        return dict(sorted(totals.items(), key=lambda item: -item[1]))

    def by_day(self, since: date) -> Mapping[date, float]:
        """Dollars per day from ``since``."""
        totals: dict[date, float] = defaultdict(float)
        for call in self._calls():
            day = datetime.fromisoformat(str(call["at"])).date()
            if day >= since:
                totals[day] += float(call["cost_usd"])
        return dict(sorted(totals.items()))

    def _calls(self) -> Iterator[Mapping[str, Any]]:
        calls = self._ledger.with_suffix(".calls.jsonl")
        if not calls.exists():
            return
        with calls.open(encoding="utf-8") as lines:
            for line in lines:
                if line.strip():
                    yield json.loads(line)
