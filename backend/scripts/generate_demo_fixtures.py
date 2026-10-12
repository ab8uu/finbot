"""Regenerate every synthetic demo fixture under tests/fixtures/demo/.

Usage (from backend/):  uv run --group fixtures python -m scripts.generate_demo_fixtures

The outputs are committed, so the test suite and the Playwright e2e run never
need a browser or Pillow. Rerun only when ``demo_fixture_data`` changes; the
data-integrity tests then confirm the regenerated files still agree.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import random
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from playwright.async_api import async_playwright

from scripts import demo_fixture_data as data
from scripts.certificate_template import (
    ENGLISH,
    ROMAN_URDU,
    URDU,
    CertificateLabels,
    render_certificate_html,
)
from scripts.demo_fixture_manifest import build_manifest, build_pii_samples, build_questions

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "demo"
PAGE_WIDTH_PX = 1240
PAGE_HEIGHT_PX = 1754
RENDER_DPI = 150
FIXED_PDF_TIMESTAMP = datetime(2026, 7, 15, tzinfo=UTC)

# Scan degradation: enough to make OCR work for it, not enough to be unreadable.
NOISE_BLEND = 0.09
BLUR_RADIUS = 0.8
CONTRAST = 0.82
MAX_SKEW_DEGREES = 1.3
JPEG_ROUND_TRIP_QUALITY = 55
SMUDGE_DARKNESS = 0.55
SMUDGE_PADDING_PX = 14
SMUDGE_BLUR = 7

VARIANTS: tuple[tuple[CertificateLabels, str, str], ...] = (
    (ENGLISH, "salary_certificate_en.pdf", "application/pdf"),
    (URDU, "salary_certificate_ur.png", "image/png"),
    (ROMAN_URDU, "salary_certificate_roman_ur.jpg", "image/jpeg"),
)

Box = dict[str, float]


async def render_page(html: str) -> tuple[bytes, dict[str, Box]]:
    """Screenshot the certificate and record where each value was drawn."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        page = await browser.new_page(viewport={"width": PAGE_WIDTH_PX, "height": PAGE_HEIGHT_PX})
        await page.set_content(html, wait_until="load")
        boxes: dict[str, Box] = {}
        for element in await page.query_selector_all("[data-field]"):
            field = await element.get_attribute("data-field")
            box = await element.bounding_box()
            if field is not None and box is not None:
                boxes[field] = {key: round(box[key], 1) for key in ("x", "y", "width", "height")}
        png = await page.screenshot(full_page=False)
        await browser.close()
    return png, boxes


def degrade_scan(png: bytes, smudge_box: Box, rng: random.Random) -> Image.Image:
    """Make a clean render look like a mediocre office scan, smudging one field."""
    image = Image.open(io.BytesIO(png)).convert("L")
    mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(mask).ellipse(
        (
            smudge_box["x"] - SMUDGE_PADDING_PX,
            smudge_box["y"] - SMUDGE_PADDING_PX,
            smudge_box["x"] + smudge_box["width"] + SMUDGE_PADDING_PX,
            smudge_box["y"] + smudge_box["height"] + SMUDGE_PADDING_PX,
        ),
        fill=255,
    )
    darker = image.point(lambda value: int(value * SMUDGE_DARKNESS))
    image = Image.composite(darker, image, mask.filter(ImageFilter.GaussianBlur(SMUDGE_BLUR)))
    noise = Image.frombytes("L", image.size, rng.randbytes(image.width * image.height))
    image = Image.blend(image, noise, NOISE_BLEND)
    skew = rng.uniform(-MAX_SKEW_DEGREES, MAX_SKEW_DEGREES)
    image = image.rotate(skew, resample=Image.Resampling.BICUBIC, fillcolor=255)
    image = image.filter(ImageFilter.GaussianBlur(BLUR_RADIUS))
    image = ImageEnhance.Contrast(image).enhance(CONTRAST)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=JPEG_ROUND_TRIP_QUALITY)
    return Image.open(io.BytesIO(buffer.getvalue())).convert("L")


def save_variant(image: Image.Image, path: Path, mime_type: str) -> None:
    """Write the scan in its variant's format; the PDF is image-only, like a real scan."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if mime_type == "application/pdf":
        image.convert("RGB").save(
            path,
            "PDF",
            resolution=RENDER_DPI,
            creationDate=FIXED_PDF_TIMESTAMP.timetuple(),
            modDate=FIXED_PDF_TIMESTAMP.timetuple(),
        )
    elif mime_type == "image/png":
        image.save(path, "PNG", optimize=True)
    else:
        image.save(path, "JPEG", quality=70)


def statement_rows() -> list[dict[str, str]]:
    """Bank statement for the tax year, with the planted discrepancies."""
    rows: list[tuple[date, str, str, str, Decimal, str]] = []
    for month in data.SALARY_MONTHS:
        if month.label == data.MISSING_SALARY_MONTH:
            continue
        amount = data.SHORT_PAID_AMOUNT if month.label == data.SHORT_PAID_MONTH else month.net
        credited = date(month.year, month.month, 28)
        narration = f"SALARY CREDIT {data.EMPLOYER_NAME_ON_BANK_STATEMENT} {month.label}"
        row = (credited, narration, f"SAL-{month.label}", data.EMPLOYER_NAME_ON_BANK_STATEMENT,
               amount, "Salary")  # fmt: skip
        rows.append(row)
        if month.label == data.DUPLICATED_MONTH:
            rows.append(row)
    rows.extend(_household_rows())
    rows.sort(key=lambda row: (row[0], row[2]))
    return [
        {
            "Transaction Date": row[0].strftime("%d/%m/%Y"),
            "Narration": row[1],
            "Reference": row[2],
            "Counterparty": row[3],
            "Amount (PKR)": data.format_statement_amount(row[4]),
            "Category": row[5],
        }
        for row in rows
    ]


def _household_rows() -> list[tuple[date, str, str, str, Decimal, str]]:
    """Ordinary debits, so the salary credits are not the only rows to match against."""
    rows: list[tuple[date, str, str, str, Decimal, str]] = []
    for index, month in enumerate(data.SALARY_MONTHS):
        day = date(month.year, month.month, 5)
        rows.append((day, "ELECTRICITY BILL PAYMENT", f"UTL-E-{month.label}",
                     "CITY POWER DISTRIBUTION CO", Decimal(f"-{14250 + index * 315}.00"),
                     "Utilities"))  # fmt: skip
        rows.append((date(month.year, month.month, 12), "ATM CASH WITHDRAWAL",
                     f"ATM-{month.label}", "", Decimal("-25000.00"), "Cash"))  # fmt: skip
    return rows


def write_statement(path: Path) -> None:
    """Write the CSV with UTF-8 and CRLF line endings, as banks typically export."""
    rows = statement_rows()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Stable, human-diffable JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")


async def render_certificates(rng: random.Random) -> dict[str, dict[str, Box]]:
    """Render, degrade and save each language variant; return its field regions."""
    regions: dict[str, dict[str, Box]] = {}
    for labels, filename, mime_type in VARIANTS:
        png, boxes = await render_page(render_certificate_html(labels))
        scan = degrade_scan(png, boxes[data.LOW_CONFIDENCE_FIELD], rng)
        save_variant(scan, FIXTURE_DIR / "documents" / filename, mime_type)
        regions[filename] = boxes
    return regions


def main() -> None:
    """Regenerate all fixtures deterministically from ``demo_fixture_data``."""
    rng = random.Random(data.SEED)  # noqa: S311 - deterministic image noise, not crypto
    regions = asyncio.run(render_certificates(rng))
    write_statement(FIXTURE_DIR / "transactions" / "bank_statement_ty2026.csv")
    write_json(FIXTURE_DIR / "manifest.json", build_manifest(regions))
    write_json(FIXTURE_DIR / "pii_samples.json", build_pii_samples())
    write_json(FIXTURE_DIR / "questions.json", build_questions())
    sys.stdout.write(f"fixtures written to {FIXTURE_DIR}\n")


if __name__ == "__main__":
    main()
