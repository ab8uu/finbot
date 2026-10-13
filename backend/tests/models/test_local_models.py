"""The real OCR and masking models on the demo fixtures (UC-04 step 4, UC-05).

``test_no_identifier_survives_masking`` is the no-PII-leaves test at the
masker, in all three languages (brief section 9). Wherever masked text is
later handed to an outbound client, the same assertion is repeated with a
spy on that client.
"""

from __future__ import annotations

from typing import Any

import pytest

from finbot.interfaces.ocr_engine import OcrResult
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker
from tests.models.conftest import VARIANTS, manifest, pii_samples

pytestmark = [
    pytest.mark.models,
    # Raised inside the model libraries while loading; not ours to fix. Exact messages only.
    pytest.mark.filterwarnings("ignore:No ccache found:UserWarning"),
    pytest.mark.filterwarnings("ignore:`torch.jit.script` is deprecated:FutureWarning"),
    pytest.mark.filterwarnings("ignore:The `resume_download` argument is deprecated:UserWarning"),
]

GROUND_TRUTH: dict[str, str] = manifest()["salary_certificate"]["ground_truth"]
IDENTIFIER_FIELDS = ("employee_cnic", "employee_ntn", "employer_ntn", "employee_iban")

# Urdu has several code points for the same letter; OCR returns the Arabic forms.
_URDU_LETTER_FORMS = str.maketrans({"\u064a": "\u06cc", "\u0643": "\u06a9", "\u0647": "\u06c1"})


def _comparable(text: str) -> str:
    return text.translate(_URDU_LETTER_FORMS).replace(" ", "")


def _identifiers_in(sample: dict[str, Any]) -> list[str]:
    return [identifier["value"] for identifier in sample["identifiers"]]


@pytest.mark.parametrize("sample", pii_samples(), ids=lambda s: s["language"])
def test_no_identifier_survives_masking(masker: GlinerPiiMasker, sample: dict[str, Any]) -> None:
    masked = masker.mask(sample["text"])

    leaked = [
        value for value in _identifiers_in(sample) if _comparable(value) in _comparable(masked.text)
    ]
    assert leaked == []


@pytest.mark.parametrize("variant", VARIANTS)
def test_ocr_reads_the_identifiers_and_totals(
    ocr_results: dict[str, OcrResult], variant: str
) -> None:
    text = ocr_results[variant].text

    expected = ["03520-7718492-5", "PK00ZZZB0000001234567890", "3,600,000", "466,000"]
    assert [value for value in expected if value not in text] == []


@pytest.mark.parametrize("variant", VARIANTS)
def test_no_certificate_identifier_survives_masking(
    masker: GlinerPiiMasker, ocr_results: dict[str, OcrResult], variant: str
) -> None:
    masked = masker.mask(ocr_results[variant].text)

    present = [GROUND_TRUTH[field] for field in IDENTIFIER_FIELDS]
    assert [value for value in present if value in masked.text] == []


@pytest.mark.parametrize(
    "variant", ["salary_certificate_en.pdf", "salary_certificate_roman_ur.jpg"]
)
def test_the_employee_name_is_masked(
    masker: GlinerPiiMasker, ocr_results: dict[str, OcrResult], variant: str
) -> None:
    masked = masker.mask(ocr_results[variant].text)

    assert GROUND_TRUTH["employee_name"] not in masked.text


def test_masking_keeps_amounts_for_later_reasoning(
    masker: GlinerPiiMasker, ocr_results: dict[str, OcrResult]
) -> None:
    masked = masker.mask(ocr_results["salary_certificate_en.pdf"].text)

    assert ("3,600,000" in masked.text, "466,000" in masked.text) == (True, True)
