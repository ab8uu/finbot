"""General replies: a greeting is answered, a tax-law question never is."""

from __future__ import annotations

import pytest

from finbot.domain.enums import QueryLanguage
from finbot.interfaces.llm_service import LlmUnavailableError
from finbot.services.reasoning.explanation_drafter import Exchange
from finbot.services.reasoning.general_replier import GeneralReplier
from tests.fakes.llm import ScriptedLlm


async def test_a_greeting_gets_the_models_reply_in_the_users_language() -> None:
    llm = ScriptedLlm({"kind": [{"kind": "general", "reply": " Walaikum assalam! "}]})

    reply = await GeneralReplier(llm).reply(
        "assalam o alaikum",
        language=QueryLanguage.ROMAN_UR,
        history=[Exchange("hi", "Hello!")],
    )

    assert reply == "Walaikum assalam!"
    assert "Roman Urdu" in llm.prompts[0]
    assert "<user>hi</user>" in llm.prompts[0]


async def test_a_tax_law_question_gets_no_general_reply() -> None:
    llm = ScriptedLlm({"kind": [{"kind": "tax_law", "reply": ""}]})

    assert await GeneralReplier(llm).reply("what is my tax", language=QueryLanguage.EN) is None


@pytest.mark.parametrize(
    "reply",
    [
        "The rate is 15% above a million.",
        "You would pay Rs. 6,000.",
        "See section 149 for that.",
        "In tax year 2026 things changed.",
    ],
)
async def test_a_reply_stating_tax_specifics_is_withheld(reply: str) -> None:
    llm = ScriptedLlm({"kind": [{"kind": "general", "reply": reply}]})

    assert await GeneralReplier(llm).reply("hello", language=QueryLanguage.EN) is None


async def test_a_reply_off_the_schema_counts_as_no_model() -> None:
    llm = ScriptedLlm({"kind": [{"kind": "general", "reply": "  "}]})

    with pytest.raises(LlmUnavailableError):
        await GeneralReplier(llm).reply("hello", language=QueryLanguage.EN)


async def test_restating_an_earlier_answer_may_repeat_its_verified_figures() -> None:
    earlier = [Exchange("تنخواہ پر ٹیکس کون کاٹتا ہے؟", "آجر سیکشن 149 کے تحت ٹیکس کاٹتا ہے")]
    llm = ScriptedLlm(
        {"kind": [{"kind": "general", "reply": "Your employer deducts it under section 149."}]}
    )

    reply = await GeneralReplier(llm).reply(
        "reply in english", language=QueryLanguage.EN, history=earlier
    )

    assert reply == "Your employer deducts it under section 149."
    assert "reply in English" in llm.prompts[0]


async def test_a_restatement_that_adds_a_new_figure_is_withheld() -> None:
    earlier = [Exchange("who deducts?", "Your employer, under section 149.")]
    llm = ScriptedLlm({"kind": [{"kind": "general", "reply": "Section 149, at 11%."}]})

    assert (
        await GeneralReplier(llm).reply(
            "say it simpler", language=QueryLanguage.EN, history=earlier
        )
        is None
    )
