"""Check every provision version in the curated corpus against the official FBR PDFs.

The corpus promises that its text is copied from the FBR consolidated
editions, with only extraction artifacts and editorial footnote markers
removed. This proves it, version by version, for every edition the version
says it was verified in:

1. Each PDF's SHA-256 must equal the one recorded in the corpus, so the check
   runs against exactly the editions cited.
2. Both texts are reduced to lower-case letters and digits. That removes
   spacing, line breaks, quotes and brackets, which PDF extraction mangles.
3. The version's text, split at each ellipsis, must appear in the edition in
   order, with nothing changed and nothing missing. The edition may hold
   more between the matched characters - footnote markers, footnotes and page
   headers that fall inside a provision - and every such run is listed in the
   report so a person can confirm none of it is law the excerpt dropped.

Download the editions (URLs are in the corpus) as ``<source_key>.pdf`` into
one directory, then, from backend/:

    uv run python -m scripts.verify_corpus <directory>

Writes ``docs/evaluation/corpus-verification.json``; exits non-zero if any
version fails.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium

BACKEND = Path(__file__).resolve().parents[1]
CORPUS = BACKEND / "corpus" / "income_tax_ordinance_2001.json"
OUTPUT = BACKEND.parent / "docs" / "evaluation" / "corpus-verification.json"
ELLIPSIS = "…"
# Footnote markers are one to three digits standing alone in the extracted text.
MARKER = re.compile(r"[0-9]{1,3}")
# How far past the previous match a segment may start (an excerpt skips text).
SEARCH_SPAN = 60_000
# Short, so a footnote marker inside a provision's first words cannot hide it.
ANCHOR_CHARS = 12


def normalize(text: str) -> str:
    """Lower-case ASCII letters and digits only."""
    return "".join(ch for ch in text.lower() if ch.isascii() and ch.isalnum())


def edition_text(path: Path) -> str:
    """Every page's text, in order."""
    document = pdfium.PdfDocument(path)
    try:
        return "\n".join(page.get_textpage().get_text_range() for page in document)
    finally:
        document.close()


@dataclass
class SegmentResult:
    """How one ellipsis-separated part of a version matched."""

    matched: bool
    reason: str | None = None
    source_runs: list[str] = field(default_factory=list)


def _align(segment: str, window: str) -> SegmentResult:
    matcher = difflib.SequenceMatcher(None, segment, window, autojunk=False)
    opcodes = matcher.get_opcodes()
    equal = [op for op in opcodes if op[0] == "equal"]
    if not equal:
        return SegmentResult(matched=False, reason="no common text")
    first, last = opcodes.index(equal[0]), opcodes.index(equal[-1])
    runs: list[str] = []
    for tag, i1, i2, j1, j2 in opcodes[first : last + 1]:
        if tag == "insert":
            runs.append(window[j1:j2])
        elif tag in {"replace", "delete"}:
            return SegmentResult(
                matched=False,
                reason=f"corpus text not in the edition: {segment[i1:i2][:80]!r}",
            )
    if equal[0][1] != 0 or equal[-1][2] != len(segment):
        return SegmentResult(matched=False, reason="the start or end of the text is missing")
    return SegmentResult(matched=True, source_runs=runs)


def _anchors(segment: str, source: str, position: int, span: int | None) -> list[int]:
    anchor = re.escape(segment[:ANCHOR_CHARS])
    found = [position + m.start() for m in re.finditer(anchor, source[position:])]
    return [start for start in found if span is None or start - position <= span]


def _window(source: str, start: int, segment: str) -> str:
    return source[start : start + len(segment) * 3 + 4_000]


def _match_from(segments: list[str], source: str, first_start: int) -> list[str] | str:
    """The skipped source runs if every segment matches from ``first_start``, else why not."""
    runs: list[str] = []
    position = first_start
    for index, segment in enumerate(segments):
        starts = [first_start] if index == 0 else _anchors(segment, source, position, SEARCH_SPAN)
        best: tuple[SegmentResult, int] | None = None
        reason = "not found"
        for start in starts:
            result = _align(segment, _window(source, start, segment))
            if not result.matched:
                reason = result.reason or reason
            elif best is None or sum(map(len, result.source_runs)) < sum(
                map(len, best[0].source_runs)
            ):
                best = (result, start)
        if best is None:
            return f"segment {index + 1}: {reason}"
        runs.extend(best[0].source_runs)
        position = best[1] + len(segment)
    return runs


def check_version(text: str, source: str) -> dict[str, Any]:
    """Match each segment of ``text`` in order inside the normalised edition.

    The first segment can match in more than one place (the table of contents
    repeats a heading), so each place is tried and the one where every segment
    matches with the least skipped text wins.
    """
    segments = [normalize(part) for part in text.split(ELLIPSIS)]
    segments = [segment for segment in segments if segment]
    best: list[str] | None = None
    failure = "segment 1: not found"
    for start in _anchors(segments[0], source, 0, None):
        outcome = _match_from(segments, source, start)
        if isinstance(outcome, str):
            failure = outcome
        elif best is None or sum(map(len, outcome)) < sum(map(len, best)):
            best = outcome
    if best is None:
        return {"verified": False, "reason": failure}
    return {
        "verified": True,
        "footnote_markers_skipped": sum(1 for run in best if MARKER.fullmatch(run)),
        "other_source_runs_skipped": [run for run in best if not MARKER.fullmatch(run)],
    }


def verify(directory: Path) -> dict[str, Any]:
    """Check every version against every edition it names."""
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    editions: dict[str, str] = {}
    sources: dict[str, Any] = {}
    for key, source in corpus["sources"].items():
        path = directory / f"{key}.pdf"
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != source["sha256"]:
            raise SystemExit(f"{path.name}: SHA-256 {digest} is not the cited edition")
        editions[key] = normalize(edition_text(path))
        sources[key] = {"title": source["title"], "sha256": digest}
    versions: dict[str, Any] = {}
    for provision in corpus["provisions"]:
        for version in provision["versions"]:
            versions[version["version_id"]] = {
                key: check_version(version["text"], editions[key]) for key in version["verified_in"]
            }
    failed = [
        version_id
        for version_id, results in versions.items()
        if not all(result["verified"] for result in results.values())
    ]
    return {"sources": sources, "failed": failed, "versions": versions}


def main() -> None:
    """Verify, save the report and fail if any version does not match."""
    if len(sys.argv) != 2:  # noqa: PLR2004 - program name plus the directory
        raise SystemExit("usage: python -m scripts.verify_corpus <directory-with-pdfs>")
    report = verify(Path(sys.argv[1]))
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    checked = sum(len(results) for results in report["versions"].values())
    sys.stdout.write(
        f"{len(report['versions'])} versions, {checked} checks, {len(report['failed'])} failed\n"
    )
    for version_id in report["failed"]:
        sys.stdout.write(f"  FAILED {version_id}: {report['versions'][version_id]}\n")
    if report["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
