"""UC-05 masking logic, with the model replaced by a scripted fake."""

from __future__ import annotations

import sys
from typing import Any

import pytest

from finbot.interfaces.pii_masker import PiiMaskingError, PiiType
from finbot.services.document_intelligence import pii_masker
from finbot.services.document_intelligence.pii_masker import (
    MAX_CHUNK_CHARS,
    GlinerPiiMasker,
    apply_masks,
    find_pattern_spans,
)

TEXT = (
    "My name is Areeb Nawaz Khokhar, CNIC 03520-7718492-5, NTN 0718492-6. "
    "Salary goes to PK00ZZZB0000001234567890. Mail areeb.khokhar@example.test or 0300-5550147."
)
IDENTIFIERS = (
    "03520-7718492-5",
    "0718492-6",
    "PK00ZZZB0000001234567890",
    "areeb.khokhar@example.test",
    "0300-5550147",
)


class ScriptedModel:
    """Stands in for GLiNER: reports the given entity texts wherever they occur."""

    def __init__(self, entities: dict[str, str] | None = None, *, fails: bool = False) -> None:
        self._entities = entities or {}
        self._fails = fails
        self.chunks: list[str] = []

    def predict_entities(self, text: str, labels: list[str], threshold: float) -> list[Any]:
        if self._fails:
            raise RuntimeError("model crashed")
        self.chunks.append(text)
        found = []
        for value, label in self._entities.items():
            start = text.find(value)
            if start >= 0:
                found.append({"start": start, "end": start + len(value), "label": label})
        return found


def _masker(model: ScriptedModel) -> GlinerPiiMasker:
    masker = GlinerPiiMasker()
    masker._model = model
    return masker


def test_every_fixed_shape_identifier_is_masked_by_pattern_alone() -> None:
    masked = _masker(ScriptedModel()).mask(TEXT)

    assert not any(identifier in masked.text for identifier in IDENTIFIERS)


def test_identifiers_become_typed_placeholders() -> None:
    masked = _masker(ScriptedModel()).mask(TEXT)

    for placeholder in ("[CNIC]", "[NTN]", "[ACCOUNT]", "[EMAIL]", "[PHONE]"):
        assert placeholder in masked.text


def test_names_come_from_the_model() -> None:
    masked = _masker(ScriptedModel({"Areeb Nawaz Khokhar": "person"})).mask(TEXT)

    assert "Areeb" not in masked.text
    assert "My name is [NAME]," in masked.text


def test_the_span_map_points_into_the_raw_text() -> None:
    masked = _masker(ScriptedModel()).mask(TEXT)

    cnic = next(span for span in masked.spans if span.pii_type is PiiType.CNIC)
    assert TEXT[cnic.start : cnic.end] == "03520-7718492-5"


def test_a_pattern_type_wins_over_the_model_guess_for_the_same_span() -> None:
    model = ScriptedModel({"NTN 0718492-6": "national identity card number"})

    masked = _masker(model).mask(TEXT)

    assert "[NTN]" in masked.text


def test_overlapping_detections_are_replaced_as_one_whole_span() -> None:
    model = ScriptedModel({"CNIC 03520-7718492-5": "national identity card number"})

    masked = _masker(model).mask(TEXT)

    assert "CNIC" not in masked.text.split("[CNIC]")[0][-6:]
    assert masked.text.count("[CNIC]") == 1


def test_text_without_identifiers_passes_through_unchanged() -> None:
    plain = "Total tax deducted 466,000 for tax year 2026."

    masked = _masker(ScriptedModel()).mask(plain)

    assert (masked.text, masked.spans) == (plain, ())


def test_urdu_digits_are_recognised_in_identifiers() -> None:
    urdu_cnic = "".join(chr(0x06F0 + int(c)) if c.isdigit() else c for c in "03520-7718492-5")

    masked = _masker(ScriptedModel()).mask(f"Shanakhti card {urdu_cnic}")

    assert masked.text == "Shanakhti card [CNIC]"


def test_amounts_and_dates_are_not_mistaken_for_identifiers() -> None:
    plain = "Gross 3,600,000 tax 466,000 issued 15-07-2026 tax year 2026"

    assert list(find_pattern_spans(plain)) == []


def test_a_model_failure_is_a_hard_stop() -> None:
    with pytest.raises(PiiMaskingError):
        _masker(ScriptedModel(fails=True)).mask(TEXT)


def test_a_surviving_identifier_fails_the_whole_masking() -> None:
    with pytest.raises(PiiMaskingError, match="survived"):
        apply_masks(TEXT, [])


def test_long_text_is_fed_to_the_model_in_bounded_chunks() -> None:
    model = ScriptedModel()
    text = ("Line of ordinary certificate text.\n" * 100)[:-1]

    _masker(model).mask(text)

    assert len(model.chunks) > 1
    assert all(len(chunk) <= MAX_CHUNK_CHARS for chunk in model.chunks)
    assert "".join(model.chunks) == text


@pytest.mark.parametrize("allow_download", [False, True])
def test_the_model_loads_from_the_local_cache_unless_preparing(
    monkeypatch: pytest.MonkeyPatch, allow_download: bool
) -> None:
    calls: list[tuple[str, str | None, bool]] = []

    class FakeGliner:
        @staticmethod
        def from_pretrained(
            name: str, *, revision: str | None, local_files_only: bool
        ) -> ScriptedModel:
            calls.append((name, revision, local_files_only))
            return ScriptedModel()

    monkeypatch.setitem(sys.modules, "gliner", type("module", (), {"GLiNER": FakeGliner}))

    GlinerPiiMasker("some/model", revision="abc123", allow_download=allow_download).warm_up()

    assert calls == [("some/model", "abc123", not allow_download)]


def test_the_default_model_is_the_fine_tuned_one_at_a_pinned_revision() -> None:
    assert (pii_masker.DEFAULT_GLINER_MODEL, len(pii_masker.DEFAULT_GLINER_REVISION)) == (
        "ab8u/gliner-finbot-pii",
        40,
    )


def test_module_exports_the_ocr_labels_it_promises() -> None:
    assert set(pii_masker.GLINER_LABELS.values()) == set(PiiType)


@pytest.mark.parametrize(
    "reference",
    [
        "I",
        "my employer",
        "Mera employer",
        "salaried individuals",
        "salried ppl",
        "my employr",
        "tankhwah daar shakhs",
        "میرا آجر",
        "تنخواہ دار افراد",
        "Abbu",
    ],
)
def test_a_reference_that_names_nobody_is_not_masked_as_a_name(reference: str) -> None:
    text = f"Does {reference} pay tax on salary?"

    masked = _masker(ScriptedModel({reference: "person"})).mask(text)

    assert masked.text == text


@pytest.mark.parametrize(
    "name", ["Ahmed Raza", "my colleague Asad", "Malik", "Mr Dar", "بلال احمد", "Sana"]
)
def test_a_span_with_any_identifying_word_is_still_masked_whole(name: str) -> None:
    masked = _masker(ScriptedModel({name: "person"})).mask(f"I asked {name} about tax.")

    assert masked.text == "I asked [NAME] about tax."
