from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.check_coverage import (
    EXIT_BELOW_FLOOR,
    EXIT_OK,
    CoverageGate,
    evaluate_gates,
    main,
)


def _file(covered: int, statements: int) -> dict[str, Any]:
    return {
        "summary": {
            "covered_lines": covered,
            "num_statements": statements,
            "covered_branches": 0,
            "num_branches": 0,
        }
    }


def _report(files: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {"files": files}


def test_evaluate_gates_aggregates_files_under_prefix() -> None:
    report = _report(
        {
            "src/finbot/api/a.py": _file(8, 10),
            "src/finbot/api/b.py": _file(10, 10),
            "src/finbot/main.py": _file(0, 10),
        }
    )

    (result,) = evaluate_gates(report, (CoverageGate("api/", 80.0),))

    assert result.percent == 90.0


def test_evaluate_gates_windows_paths_are_matched() -> None:
    report = _report({"src\\finbot\\domain\\x.py": _file(1, 2)})

    (result,) = evaluate_gates(report, (CoverageGate("domain/", 95.0),))

    assert result.passed is False


def test_evaluate_gates_prefix_without_files_passes() -> None:
    report = _report({"src/finbot/main.py": _file(1, 1)})

    (result,) = evaluate_gates(report, (CoverageGate("services/reasoning/rules/", 95.0),))

    assert (result.percent, result.passed) == (None, True)


def test_evaluate_gates_counts_branches() -> None:
    file_data = _file(10, 10)
    file_data["summary"].update({"covered_branches": 0, "num_branches": 10})
    report = _report({"src/finbot/api/a.py": file_data})

    (result,) = evaluate_gates(report, (CoverageGate("api/", 80.0),))

    assert result.percent == 50.0


def test_main_returns_failure_when_a_gate_is_below_floor(tmp_path: Path) -> None:
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps(_report({"src/finbot/api/a.py": _file(1, 10)})), encoding="utf-8")

    assert main(["check_coverage.py", str(path)]) == EXIT_BELOW_FLOOR


def test_main_returns_success_when_every_gate_passes(tmp_path: Path) -> None:
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps(_report({"src/finbot/api/a.py": _file(10, 10)})), encoding="utf-8")

    assert main(["check_coverage.py", str(path)]) == EXIT_OK
