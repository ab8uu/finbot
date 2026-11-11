"""Reading salary-certificate fields out of OCR lines (UC-04 step 7, FR-DOC-03).

Extraction works on the RAW, unmasked text, in-process: reconciliation must
later compare real identifiers and names (brief section 8, pipeline order).

The layout is read the way a person reads it, in two parts:

* Details are label/value pairs. A line is recognised as a label by fuzzy
  comparison with known wordings in English, Roman Urdu and Urdu. Its value
  is either on the same line after a colon ("Employer NTN: 0912345-7") or the
  nearest other line on the same row. Nearest-on-the-row works in both
  directions, so right-to-left Urdu needs no special case.
* The monthly table is anchored on its column headers. Each number is
  assigned to the header column nearest to it horizontally, so the column
  order may differ between languages. Data rows are taken top to bottom as
  the months of the tax year, and the row labelled Total holds the totals.

A field that cannot be found is still returned, with no value and zero
confidence, so a person is asked for it rather than it silently vanishing.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from finbot.domain.document_kinds import DocumentKind, TableLayout
from finbot.domain.enums import DocumentType
from finbot.domain.field_values import ValueKind
from finbot.domain.salary_certificate import (
    GROSS,
    NET,
    TAX,
    TOTAL_GROSS,
    TOTAL_NET,
    TOTAL_TAX,
    FieldSpec,
    field_specs,
    monthly_field,
    tax_year_periods,
)
from finbot.interfaces.ocr_engine import BoundingBox, OcrLine, OcrPage, OcrResult
from finbot.services.document_intelligence.text_matching import (
    best_similarity,
    fold,
    label_part,
    leading_similarity,
)

LABEL_MATCH_THRESHOLD = 0.7
# A value tied to its label by layout alone is slightly less certain than one on the same line.
SAME_ROW_LOCATION = 0.95
EMPLOYER_NAME_LOCATION = 0.9
MIN_LETTERHEAD_CHARS = 3
# A full table row maps onto the columns by order alone, whatever the header OCR made of
# the headings; a partial row is placed by alignment, which leans on the header reading.
FULL_ROW_LOCATION = 0.98

# Known wordings of each detail label: English, Roman Urdu, Urdu.
DETAIL_LABELS: dict[str, tuple[str, ...]] = {
    "employer_ntn": ("employer ntn", "ntn of employer", "aajir ka ntn", "آجر کا این ٹی این"),
    "employee_name": ("employee name", "name of employee", "mulazim ka naam", "ملازم کا نام"),
    "employee_cnic": (
        "cnic",
        "cnic no",
        "employee cnic",
        "shanakhti card number",
        "شناختی کارڈ نمبر",
    ),
    "employee_ntn": ("ntn", "employee ntn", "این ٹی این"),
    "designation": ("designation", "ohda", "عہدہ"),
    "employee_number": (
        "employee no",
        "employee number",
        "employee code",
        "mulazim number",
        "ملازم نمبر",
    ),
    "employee_iban": (
        "salary account iban",
        "iban",
        "bank account",
        "tankhwah account iban",
        "تنخواہ اکاؤنٹ iban",
    ),
    "issue_date": ("date of issue", "issue date", "jaari karne ki tareekh", "تاریخ اجراء"),
    "tax_year": ("tax year", "tax saal", "ٹیکس سال"),
}
COLUMN_LABELS: dict[str, tuple[str, ...]] = {
    GROSS: ("gross salary rs", "gross salary", "kul tankhwah rs", "مجموعی تنخواہ روپے"),
    TAX: (
        "income tax deducted rs",
        "tax deducted",
        "kaata gaya income tax rs",
        "منہا شدہ انکم ٹیکس روپے",
    ),
    NET: ("net paid rs", "net salary", "khalis adaigi rs", "خالص ادائیگی روپے"),
}
TOTAL_LABELS = ("total", "kul", "کل")

_AMOUNT = re.compile(r"^\d{1,3}(,\d{3})+(\.\d{1,2})?$|^\d+(\.\d{1,2})?$")
_YEAR = re.compile(r"(?<![\d-])(20\d\d)(?![\d-])")
_DATE = re.compile(r"\d{1,2}[-/.]\d{1,2}[-/.]\d{4}|\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True, slots=True)
class RawField:
    """One field as found on the page, before normalisation and validation.

    ``recognition`` is the OCR score of the text; ``location`` is how surely
    that text was tied to this field. Both are 0 when nothing was found.
    """

    spec: FieldSpec
    raw_text: str | None
    recognition: float
    location: float
    page: int | None
    box: BoundingBox | None

    @property
    def found(self) -> bool:
        """Whether any text was found for this field."""
        return self.raw_text is not None


def extract_salary_certificate(ocr: OcrResult, tax_year: int) -> tuple[RawField, ...]:
    """Every field of a salary certificate for ``tax_year``; missing ones carry no value."""
    found: dict[str, RawField] = {}
    for page in ocr.pages:
        for name, field in _details(page, tax_year).items():
            found.setdefault(name, field)
        for name, field in _table(page, tax_year).items():
            found.setdefault(name, field)
    if ocr.pages and "employer_name" not in found:
        employer = _employer_name(ocr.pages[0])
        if employer is not None:
            found["employer_name"] = employer
    return tuple(found.get(spec.name, _missing(spec)) for spec in field_specs(tax_year))


def _missing(spec: FieldSpec) -> RawField:
    return RawField(spec, None, 0.0, 0.0, None, None)


def _specs_by_name(tax_year: int) -> dict[str, FieldSpec]:
    return {spec.name: spec for spec in field_specs(tax_year)}


# --- Details -----------------------------------------------------------------------


def _details(page: OcrPage, tax_year: int) -> dict[str, RawField]:
    specs = _specs_by_name(tax_year)
    labels = _label_lines(page)
    label_indexes = {index for index, _ in labels.values()}
    fields: dict[str, RawField] = {}
    for name, (index, score) in labels.items():
        line = page.lines[index]
        value = _inline_value(name, line.text)
        if value is not None:
            fields[name] = RawField(
                specs[name], value, line.confidence, score, page.number, line.box
            )
            continue
        neighbour = _nearest_on_row(page.lines, index, exclude=label_indexes)
        if neighbour is not None:
            text = _value_in(name, neighbour.text)
            if text is not None:
                fields[name] = RawField(
                    specs[name],
                    text,
                    neighbour.confidence,
                    score * SAME_ROW_LOCATION,
                    page.number,
                    neighbour.box,
                )
    return fields


def _label_lines(
    page: OcrPage, labels: Mapping[str, tuple[str, ...]] = DETAIL_LABELS
) -> dict[str, tuple[int, float]]:
    """Each detail field's best label line on the page: field -> (line index, similarity)."""
    best: dict[str, tuple[int, float]] = {}
    if not labels:
        return best
    for index, line in enumerate(page.lines):
        label = label_part(line.text)
        scores = {name: leading_similarity(label, wordings) for name, wordings in labels.items()}
        name = max(scores, key=lambda key: scores[key])
        score = scores[name]
        if score < LABEL_MATCH_THRESHOLD:
            continue
        previous = best.get(name)
        # "Sales tax" begins "Sales tax registration no" just as well: on a tie, the
        # line that is the label and nothing more wins.
        if (
            previous is None
            or score > previous[1]
            or (
                score == previous[1]
                and best_similarity(label, labels[name])
                > best_similarity(label_part(page.lines[previous[0]].text), labels[name])
            )
        ):
            best[name] = (index, score)
    return best


def _inline_value(name: str, text: str) -> str | None:
    """The value written after the label on the same line, if any."""
    if ":" in text:
        return _value_in(name, text.split(":", 1)[1])
    if name == "tax_year":
        return _value_in(name, text)
    return None


def _value_in(name: str, text: str) -> str | None:
    """The part of ``text`` that can be this field's value."""
    text = text.strip()
    if not text:
        return None
    if name == "tax_year":
        match = _YEAR.search(text)
        return match.group(1) if match else None
    if name == "issue_date":
        match = _DATE.search(text)
        return match.group(0) if match else None
    return text


def _same_row(a: BoundingBox, b: BoundingBox) -> bool:
    overlap = min(a.bottom, b.bottom) - max(a.top, b.top)
    return overlap > 0.5 * min(a.height, b.height)


def _nearest_on_row(lines: Sequence[OcrLine], index: int, *, exclude: set[int]) -> OcrLine | None:
    label = lines[index].box
    candidates = [
        line
        for other, line in enumerate(lines)
        if other != index and other not in exclude and _same_row(label, line.box)
    ]
    if not candidates:
        return None

    def gap(line: OcrLine) -> float:
        return max(line.box.left - label.right, label.left - line.box.right, 0.0)

    return min(candidates, key=gap)


def _employer_name(page: OcrPage) -> RawField | None:
    """The letterhead: the first line of the page that is words rather than numbers."""
    for line in page.lines:
        if len(fold(line.text)) > MIN_LETTERHEAD_CHARS and not any(
            character.isdigit() for character in line.text
        ):
            spec = next(s for s in field_specs(2000) if s.name == "employer_name")
            return RawField(
                spec, line.text, line.confidence, EMPLOYER_NAME_LOCATION, page.number, line.box
            )
    return None


# --- Monthly table -----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Column:
    name: str
    left: float
    right: float
    bottom: float
    score: float


def _table(page: OcrPage, tax_year: int) -> dict[str, RawField]:
    columns = _columns(page)
    if len(columns) < 2:  # noqa: PLR2004 - without two headers there is no table to read
        return {}
    header_bottom = max(column.bottom for column in columns)
    rows = _rows([line for line in page.lines if line.box.center_y > header_bottom])
    specs = _specs_by_name(tax_year)
    periods = iter(tax_year_periods(tax_year))
    fields: dict[str, RawField] = {}
    for row in rows:
        amounts = [line for line in row if _AMOUNT.match(line.text.replace(" ", ""))]
        if not amounts:
            continue
        if any(best_similarity(line.text, TOTAL_LABELS) >= LABEL_MATCH_THRESHOLD for line in row):
            targets = {GROSS: TOTAL_GROSS, TAX: TOTAL_TAX, NET: TOTAL_NET}
            fields.update(_cells(amounts, columns, targets, specs, page.number))
            break
        period = next(periods, None)
        if period is None:
            break
        targets = {column: monthly_field(period, column) for column in (GROSS, TAX, NET)}
        fields.update(_cells(amounts, columns, targets, specs, page.number))
    return fields


def _columns(page: OcrPage) -> list[_Column]:
    best: dict[str, _Column] = {}
    for line in page.lines:
        for name, wordings in COLUMN_LABELS.items():
            score = best_similarity(line.text, wordings)
            previous = best.get(name)
            if score >= LABEL_MATCH_THRESHOLD and (previous is None or score > previous.score):
                best[name] = _Column(name, line.box.left, line.box.right, line.box.bottom, score)
    return list(best.values())


def _rows(lines: Sequence[OcrLine]) -> list[list[OcrLine]]:
    """Group lines into rows, top to bottom."""
    rows: list[list[OcrLine]] = []
    for line in sorted(lines, key=lambda candidate: candidate.box.center_y):
        if rows and (
            _same_row(rows[-1][0].box, line.box)
            # A skewed scan tilts a wide row: its far cell sits lower than its first,
            # yet still inside the band the row's cells cover together.
            or line.box.center_y < max(cell.box.bottom for cell in rows[-1])
        ):
            rows[-1].append(line)
        else:
            rows.append([line])
    return rows


def _cells(
    amounts: Sequence[OcrLine],
    columns: Sequence[_Column],
    targets: dict[str, str],
    specs: dict[str, FieldSpec],
    page_number: int,
) -> dict[str, RawField]:
    """Put each amount under its column.

    With one amount per column the left-to-right order decides, whatever the
    language. Otherwise each amount goes to the column whose header ends
    nearest to where the amount ends: figures are right-aligned under their
    headings in either direction of writing.
    """
    placed: list[tuple[OcrLine, _Column, float]]
    if len(amounts) == len(columns):
        placed = [
            (line, column, FULL_ROW_LOCATION)
            for line, column in zip(
                sorted(amounts, key=lambda line: line.box.left),
                sorted(columns, key=lambda column: column.left),
                strict=True,
            )
        ]
    else:
        placed = []
        for line in amounts:
            column = min(columns, key=lambda candidate: abs(candidate.right - line.box.right))
            placed.append((line, column, column.score * SAME_ROW_LOCATION))
    cells: dict[str, RawField] = {}
    for line, column, location in placed:
        name = targets[column.name]
        if name not in cells:
            cells[name] = RawField(
                specs[name], line.text, line.confidence, location, page_number, line.box
            )
    return cells


# --- Any other kind of document (domain.document_kinds) --------------------------------

_MONEY_IN = re.compile(r"\d[\d,]*(?:\.\d{1,2})?")


def extract_document(kind: DocumentKind, ocr: OcrResult, tax_year: int) -> tuple[RawField, ...]:
    """Every field of a document of ``kind``; missing header fields carry no value.

    Table rows are returned only as far as the page has them: a missing row is
    not a missing field, so an invoice with three items has three rows. A table
    that runs on to the next page carries on numbering its rows there.
    """
    if kind.document_type is DocumentType.SALARY_CERTIFICATE:
        return extract_salary_certificate(ocr, tax_year)
    specs = {spec.name: spec for spec in kind.field_specs(tax_year)}
    found: dict[str, RawField] = {}
    rows_so_far = 0
    for page in ocr.pages:
        outside = page
        if kind.table is not None:
            cells, table_lines, rows_so_far = _kind_table(kind.table, page, specs, rows_so_far)
            for name, raw in cells.items():
                found.setdefault(name, raw)
            # A table's own total row is not the document's total.
            outside = replace(
                page, lines=tuple(line for line in page.lines if line not in table_lines)
            )
        for name, raw in _kind_details(kind, outside, specs).items():
            found.setdefault(name, raw)
    if ocr.pages and kind.letterhead_field and kind.letterhead_field not in found:
        letterhead = _letterhead(ocr.pages[0], specs[kind.letterhead_field])
        if letterhead is not None:
            found[kind.letterhead_field] = letterhead
    header = [found.get(spec.name, _missing(spec)) for spec in kind.header]
    rows = [raw for name, raw in found.items() if name not in {s.name for s in kind.header}]
    return (*header, *sorted(rows, key=lambda raw: raw.spec.name))


def _kind_details(
    kind: DocumentKind, page: OcrPage, specs: Mapping[str, FieldSpec]
) -> dict[str, RawField]:
    labels = _label_lines(page, kind.labels)
    label_indexes = {index for index, _ in labels.values()}
    fields: dict[str, RawField] = {}
    for name, best in labels.items():
        # The best-matching line may be no label at all (a title that begins with
        # the same words): then the next line that matches and holds a value wins.
        for index, score in (best, *_other_label_lines(page, kind.labels[name], best[0])):
            raw = _labelled_value(page, index, score, specs[name], label_indexes)
            if raw is not None:
                fields[name] = raw
                break
    return fields


def _other_label_lines(
    page: OcrPage, wordings: tuple[str, ...], chosen: int
) -> list[tuple[int, float]]:
    scored = [
        (index, leading_similarity(label_part(line.text), wordings))
        for index, line in enumerate(page.lines)
        if index != chosen
    ]
    return sorted(
        ((index, score) for index, score in scored if score >= LABEL_MATCH_THRESHOLD),
        key=lambda found: -found[1],
    )


def _labelled_value(
    page: OcrPage, index: int, score: float, spec: FieldSpec, label_indexes: set[int]
) -> RawField | None:
    line = page.lines[index]
    if ":" in line.text:
        value = _typed_value(spec, line.text.split(":", 1)[1])
        if value is not None:
            return RawField(spec, value, line.confidence, score, page.number, line.box)
    neighbour = _nearest_on_row(page.lines, index, exclude=label_indexes - {index})
    if neighbour is None:
        return None
    value = _typed_value(spec, neighbour.text)
    if value is None:
        return None
    return RawField(
        spec, value, neighbour.confidence, score * SAME_ROW_LOCATION, page.number, neighbour.box
    )


def _typed_value(spec: FieldSpec, text: str) -> str | None:
    """The part of ``text`` that can hold a value of this field's kind."""
    text = text.strip()
    if not text:
        return None
    pattern = {ValueKind.TAX_YEAR: _YEAR, ValueKind.DATE: _DATE, ValueKind.MONEY: _MONEY_IN}.get(
        spec.kind
    )
    if pattern is None:
        return text
    match = pattern.search(text)
    return match.group(match.lastindex or 0) if match else None


def _letterhead(page: OcrPage, spec: FieldSpec) -> RawField | None:
    for line in page.lines:
        if len(fold(line.text)) > MIN_LETTERHEAD_CHARS and not any(
            character.isdigit() for character in line.text
        ):
            return RawField(
                spec, line.text, line.confidence, EMPLOYER_NAME_LOCATION, page.number, line.box
            )
    return None


def _kind_table(
    table: TableLayout, page: OcrPage, specs: Mapping[str, FieldSpec], rows_before: int = 0
) -> tuple[dict[str, RawField], set[OcrLine], int]:
    """The table's cells, every line from its header row to its total row, and rows so far."""
    best: dict[str, _Column] = {}
    for line in page.lines:
        for name, (_, wordings) in table.columns.items():
            score = best_similarity(line.text, wordings)
            previous = best.get(name)
            if score >= LABEL_MATCH_THRESHOLD and (previous is None or score > previous.score):
                best[name] = _Column(name, line.box.left, line.box.right, line.box.bottom, score)
    columns = list(best.values())
    if len(columns) < 2:  # noqa: PLR2004 - without two headers there is no table to read
        return {}, set(), rows_before
    header_bottom = max(column.bottom for column in columns)
    fields: dict[str, RawField] = {}
    header_top = min(_header_top(page, column) for column in columns)
    table_lines = {line for line in page.lines if header_top <= line.box.center_y <= header_bottom}
    number = rows_before
    for row in _rows([line for line in page.lines if line.box.center_y > header_bottom]):
        if any(
            best_similarity(line.text, table.end_labels) >= LABEL_MATCH_THRESHOLD for line in row
        ):
            break
        table_lines.update(row)
        if any(
            best_similarity(line.text, table.total_labels) >= LABEL_MATCH_THRESHOLD for line in row
        ):
            break
        cells = _row_cells(row, columns)
        if not cells:
            continue
        if number == table.max_rows:
            break
        number += 1
        for column, line in cells.items():
            spec = specs[table.row_field(number, column.name)]
            value = _typed_value(spec, line.text)
            if value is not None:
                fields[spec.name] = RawField(
                    spec,
                    value,
                    line.confidence,
                    column.score * SAME_ROW_LOCATION,
                    page.number,
                    line.box,
                )
    return fields, table_lines, number


def _header_top(page: OcrPage, column: _Column) -> float:
    return next(
        line.box.top
        for line in page.lines
        if line.box.left == column.left and line.box.bottom == column.bottom
    )


def _row_cells(row: Sequence[OcrLine], columns: Sequence[_Column]) -> dict[_Column, OcrLine]:
    """Each line of a row under its own column, overlapping lines first.

    The lines that overlap a header take that column; the rest each go to the
    nearest column still free.

    Placing overlaps first matters when text is aligned away from its header:
    an Urdu narration sits flush right under a centred heading, nearer the date
    column's edge than its own, and must not take the date's place.
    """

    def overlap(column: _Column, line: OcrLine) -> float:
        return min(column.right, line.box.right) - max(column.left, line.box.left)

    cells: dict[_Column, OcrLine] = {}
    waiting: list[OcrLine] = []
    for line in row:
        column = max(columns, key=lambda candidate: overlap(candidate, line))
        if overlap(column, line) > 0 and column not in cells:
            cells[column] = line
        else:
            waiting.append(line)
    for line in waiting:
        free = [column for column in columns if column not in cells]
        if free:
            centre = (line.box.left + line.box.right) / 2
            cells[min(free, key=lambda c: abs((c.left + c.right) / 2 - centre))] = line
    has_amount = any(_AMOUNT.match(cell.text.replace(" ", "")) for cell in cells.values())
    return cells if has_amount else {}


def labels_found(ocr: OcrResult, labels: Mapping[str, tuple[str, ...]]) -> set[str]:
    """The fields whose labels appear anywhere in the document."""
    return {name for page in ocr.pages for name in _label_lines(page, labels)}
