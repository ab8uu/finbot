"""Small talk is answered by fixed rules; anything more goes to the full pipeline."""

from __future__ import annotations

import pytest

from finbot.domain.enums import QueryLanguage
from finbot.domain.small_talk import (
    SmallTalk,
    small_talk,
    small_talk_language,
    small_talk_reply,
)


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("hello", SmallTalk.GREETING),
        ("Hiii!!", SmallTalk.GREETING),
        ("Assalam o Alaikum", SmallTalk.GREETING),
        ("السلام علیکم", SmallTalk.GREETING),
        ("hi, how are you?", SmallTalk.GREETING),
        ("thanks!", SmallTalk.THANKS),
        ("shukriya", SmallTalk.THANKS),
        ("hi, what can you do?", SmallTalk.HELP),
        ("Allah Hafiz", SmallTalk.BYE),
        ("thanks, bye", SmallTalk.BYE),
    ],
)
def test_small_talk_is_recognised(text: str, kind: SmallTalk) -> None:
    assert small_talk(text) is kind


@pytest.mark.parametrize(
    "text",
    [
        "hello, how much tax is cut from my salary?",
        "hi my CNIC is 35202-1234567-1",
        "salary tax",
        "",
        "hello " * 20,
    ],
)
def test_anything_more_is_not_small_talk(text: str) -> None:
    assert small_talk(text) is None


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("hello", QueryLanguage.EN),
        ("Assalam o Alaikum", QueryLanguage.ROMAN_UR),
        ("shukriya", QueryLanguage.ROMAN_UR),
        ("السلام علیکم", QueryLanguage.UR),
    ],
)
def test_reply_language_follows_the_message(text: str, language: QueryLanguage) -> None:
    assert small_talk_language(text) is language


def test_every_kind_has_a_reply_in_every_language() -> None:
    for kind in SmallTalk:
        for language in QueryLanguage:
            assert small_talk_reply(kind, language)
