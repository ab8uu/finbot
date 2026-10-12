"""Enforce the per-package coverage floors from brief section 9.

coverage.py supports one global ``fail_under``; the brief sets different floors
for the tax rules, the services and the gateway. This script reads the JSON
report (``coverage json``) and fails if any package is under its floor.

Usage: python scripts/check_coverage.py coverage.json
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PACKAGE_ROOT = "src/finbot/"
EXIT_OK = 0
EXIT_BELOW_FLOOR = 1


@dataclass(frozen=True, slots=True)
class CoverageGate:
    """A minimum percentage for every file under ``prefix`` (relative to the package)."""

    prefix: str
    floor: float


# Order matters only for reporting; every gate is checked independently.
GATES: tuple[CoverageGate, ...] = (
    CoverageGate("domain/", 95.0),
    CoverageGate("services/reasoning/rules/", 95.0),
    CoverageGate("services/", 85.0),
    CoverageGate("api/", 80.0),
    CoverageGate("", 80.0),  # overall backend
)


@dataclass(frozen=True, slots=True)
class GateResult:
    """Measured coverage for one gate; ``percent`` is None when it matches no file."""

    gate: CoverageGate
    percent: float | None

    @property
    def passed(self) -> bool:
        """A gate with no matching files cannot fail - nothing exists to cover yet."""
        return self.percent is None or self.percent >= self.gate.floor


def _relative_path(path: str) -> str:
    normalized = path.replace("\\", "/")
    marker = normalized.find(PACKAGE_ROOT)
    return normalized[marker + len(PACKAGE_ROOT) :] if marker >= 0 else normalized


def evaluate_gates(
    report: dict[str, Any], gates: tuple[CoverageGate, ...] = GATES
) -> list[GateResult]:
    """Compute statement-plus-branch coverage per gate from a coverage JSON report."""
    results: list[GateResult] = []
    for gate in gates:
        covered = total = 0
        for path, data in report["files"].items():
            if not _relative_path(path).startswith(gate.prefix):
                continue
            summary = data["summary"]
            covered += summary["covered_lines"] + summary.get("covered_branches", 0)
            total += summary["num_statements"] + summary.get("num_branches", 0)
        percent = round(100.0 * covered / total, 2) if total else None
        results.append(GateResult(gate=gate, percent=percent))
    return results


def main(argv: list[str]) -> int:
    """Print one line per gate and return non-zero if any gate is below its floor."""
    report = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    results = evaluate_gates(report)
    for result in results:
        label = result.gate.prefix or "(overall)"
        measured = "no files" if result.percent is None else f"{result.percent:.2f}%"
        verdict = "ok" if result.passed else "BELOW FLOOR"
        sys.stdout.write(f"{label:<28} {measured:>9}  floor {result.gate.floor:.0f}%  {verdict}\n")
    return EXIT_OK if all(result.passed for result in results) else EXIT_BELOW_FLOOR


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
