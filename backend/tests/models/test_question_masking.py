"""Brief section 9: no unmasked identifier in a tax question reaches the model or the embedder.

Each PII sample - English, Urdu and Roman Urdu - is asked as part of a tax
question and run through the whole question graph with the real GLiNER
masker. Spies stand in for ``ILlmService`` and the embedding service and
record every payload; none may hold an identifier, and neither may the
stored question or the audit trail.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker
from tests.fakes.harness import build_harness
from tests.fakes.llm import answers_reply, draft_reply, verdicts_reply
from tests.fakes.reasoning import ReasoningHarness
from tests.models.conftest import pii_samples
from tests.unit.services.retrieval.knowledge_base import loaded_stores

pytestmark = [
    pytest.mark.models,
    pytest.mark.filterwarnings("ignore:`torch.jit.script` is deprecated:FutureWarning"),
    pytest.mark.filterwarnings("ignore:The `resume_download` argument is deprecated:UserWarning"),
]

FOLLOW_ON = {
    "EN": " Who deducts the tax on my salary?",
    "UR": " میری تنخواہ پر ٹیکس کون کاٹتا ہے؟",
    "ROMAN_UR": " Meri tankhwah par tax kaun kaat ta hai?",
}


def _leaks(sample: dict[str, Any], texts: list[str]) -> list[str]:
    return [
        identifier["value"]
        for identifier in sample["identifiers"]
        for text in texts
        if identifier["value"].replace(" ", "") in text.replace(" ", "")
    ]


@pytest.mark.parametrize("sample", pii_samples(), ids=lambda sample: sample["language"])
async def test_no_identifier_in_a_question_reaches_the_model_or_the_embedder(
    masker: GlinerPiiMasker, sample: dict[str, Any]
) -> None:
    m5 = ReasoningHarness(build_harness(), await loaded_stores(), masker=masker)
    user = await m5.harness.register_verified()
    m5.llm.queue("answer", draft_reply("a", ("c", ["E1"], "q?")))
    m5.llm.queue("answers", answers_reply("a"))
    m5.llm.queue("verdicts", verdicts_reply(True))
    question = sample["text"] + FOLLOW_ON.get(sample["language"], FOLLOW_ON["EN"])

    query = await m5.ask(user, question[:1000])

    embedded = [text for call in m5.stores.embeddings.calls for text in call]
    assert embedded
    assert m5.llm.prompts
    assert _leaks(sample, embedded) == []
    assert _leaks(sample, m5.llm.prompts) == []
    assert _leaks(sample, [query.question_text or ""]) == []
    assert _leaks(sample, [json.dumps(e.details) for e in m5.harness.store.state.audit]) == []


HOLDOUT = json.loads(
    (
        Path(__file__).resolve().parents[1] / "fixtures" / "reasoning" / "masking_holdout.json"
    ).read_text(encoding="utf-8")
)["cases"]


@pytest.mark.parametrize("case", HOLDOUT, ids=lambda case: case["text"][:30])
def test_every_name_and_number_in_a_held_out_question_is_still_masked(
    masker: GlinerPiiMasker, case: dict[str, Any]
) -> None:
    masked = masker.mask(case["text"])

    assert [i for i in case["identifiers"] if i in masked.text] == []
