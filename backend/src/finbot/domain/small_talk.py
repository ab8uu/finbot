# ruff: noqa: RUF001 - Urdu replies end sentences with the Urdu full stop.
"""Greetings, thanks and "what can you do?": answered at once, by fixed rules.

A message that is only small talk needs no law, no model and no worker: it is
answered when it is asked, free and instantly, in the language it was written
in. Only short messages made entirely of known phrases count, so a real
question that happens to start with "hi" still goes to the full pipeline. The
text is a fixed phrase, so it holds nothing personal to mask.
"""

from __future__ import annotations

import re
import unicodedata
from enum import StrEnum

from finbot.domain.enums import QueryLanguage

MAX_SMALL_TALK_CHARS = 60


class SmallTalk(StrEnum):
    """Which kind of small talk a message is."""

    GREETING = "greeting"
    THANKS = "thanks"
    HELP = "help"
    BYE = "bye"


_PHRASES: dict[SmallTalk, tuple[str, ...]] = {
    SmallTalk.GREETING: (
        "hi",
        "hii",
        "hey",
        "hello",
        "helo",
        "hello there",
        "hi there",
        "hey there",
        "good morning",
        "good afternoon",
        "good evening",
        "salam",
        "salaam",
        "slam",
        "assalam o alaikum",
        "assalamualaikum",
        "assalam alaikum",
        "asalam o alaikum",
        "aoa",
        "as salam alaikum",
        "salam alaikum",
        "adaab",
        "how are you",
        "how are you doing",
        "kya haal hai",
        "kaise ho",
        "kesay ho",
        "kaisay hain",
        "السلام علیکم",
        "السلام عليكم",
        "سلام",
        "آداب",
        "کیا حال ہے",
        "آپ کیسے ہیں",
    ),
    SmallTalk.THANKS: (
        "thanks",
        "thank you",
        "thank you so much",
        "thanks a lot",
        "thx",
        "ty",
        "shukriya",
        "shukria",
        "bohat shukriya",
        "jazakallah",
        "jazak allah",
        "ok thanks",
        "okay thanks",
        "great thanks",
        "شکریہ",
        "بہت شکریہ",
        "جزاک اللہ",
    ),
    SmallTalk.HELP: (
        "help",
        "what can you do",
        "what do you do",
        "who are you",
        "what are you",
        "how can you help",
        "how can you help me",
        "what can i ask",
        "what can i ask you",
        "tum kya kar sakte ho",
        "aap kya kar sakte hain",
        "aap kaun ho",
        "aap kon ho",
        "آپ کیا کر سکتے ہیں",
        "آپ کون ہیں",
        "مدد",
    ),
    SmallTalk.BYE: (
        "bye",
        "goodbye",
        "good bye",
        "see you",
        "allah hafiz",
        "khuda hafiz",
        "اللہ حافظ",
        "خدا حافظ",
    ),
}

_LOOKUP = {phrase: kind for kind, phrases in _PHRASES.items() for phrase in phrases}
# Punctuation, emoji and other symbols between and around the words.
_NOISE = re.compile(r"[^\w\s]+")
# "hiii", "hellooo", "thanksss": a letter typed three times or more counts once.
_STRETCHED = re.compile(r"(\w)\1{2,}")
_SEPARATORS = re.compile(r"\s*(?:\band\b|&|,|\.|!|\n|اور)\s*")

_REPLIES: dict[SmallTalk, dict[QueryLanguage, str]] = {
    SmallTalk.GREETING: {
        QueryLanguage.EN: (
            "Hello! I'm FinBot. Ask me about income tax in Pakistan - for example, how"
            " much tax is cut from your salary - or attach a salary certificate or bank"
            " statement and I'll check it for you."
        ),
        QueryLanguage.ROMAN_UR: (
            "Assalam o Alaikum! Main FinBot hoon. Mujh se Pakistan ke income tax ke baare"
            " mein poochein - maslan aap ki salary se kitna tax katta hai - ya apna salary"
            " certificate ya bank statement attach karein, main check kar doon ga."
        ),
        QueryLanguage.UR: (
            "السلام علیکم! میں فن بوٹ ہوں۔ مجھ سے پاکستان کے انکم ٹیکس کے بارے میں پوچھیں،"
            " مثلاً آپ کی تنخواہ سے کتنا ٹیکس کٹتا ہے، یا اپنا سیلری سرٹیفکیٹ یا بینک"
            " اسٹیٹمنٹ لگائیں، میں چیک کر دوں گا۔"
        ),
    },
    SmallTalk.THANKS: {
        QueryLanguage.EN: "You're welcome! Ask me anything else about your tax.",
        QueryLanguage.ROMAN_UR: (
            "Koi baat nahi! Tax ke baare mein kuch aur poochna ho to zaroor poochein."
        ),
        QueryLanguage.UR: "کوئی بات نہیں! ٹیکس کے بارے میں کچھ اور پوچھنا ہو تو ضرور پوچھیں۔",
    },
    SmallTalk.HELP: {
        QueryLanguage.EN: (
            "I can help you with Pakistan's income tax in three ways:\n"
            '- Answer questions, such as "Who cuts tax from my salary?"\n'
            '- Calculate your tax, such as "Calculate tax on a salary of 36 lakh for 2026"\n'
            "- Read your documents: attach a salary certificate, tax certificate, invoice or"
            " bank statement, and I'll explain it or find mistakes."
        ),
        QueryLanguage.ROMAN_UR: (
            "Main teen tareeqon se Pakistan ke income tax mein madad kar sakta hoon:\n"
            '- Sawalon ke jawab, jaise "Meri salary se tax kaun kaat\'ta hai?"\n'
            '- Tax ka hisaab, jaise "36 lakh salary pe 2026 ka tax calculate karo"\n'
            "- Documents parhna: salary certificate, tax certificate, invoice ya bank"
            " statement attach karein, main samjha doon ga ya ghaltiyan dhoond doon ga."
        ),
        QueryLanguage.UR: (
            "میں تین طریقوں سے پاکستان کے انکم ٹیکس میں مدد کر سکتا ہوں:\n"
            '- سوالوں کے جواب، جیسے "میری تنخواہ سے ٹیکس کون کاٹتا ہے؟"\n'
            '- ٹیکس کا حساب، جیسے "36 لاکھ تنخواہ پر 2026 کا ٹیکس بتائیں"\n'
            "- دستاویزات پڑھنا: سیلری سرٹیفکیٹ، ٹیکس سرٹیفکیٹ، انوائس یا بینک اسٹیٹمنٹ"
            " لگائیں، میں سمجھا دوں گا یا غلطیاں ڈھونڈ دوں گا۔"
        ),
    },
    SmallTalk.BYE: {
        QueryLanguage.EN: "Goodbye! Come back any time you have a tax question.",
        QueryLanguage.ROMAN_UR: "Allah Hafiz! Jab bhi tax ka koi sawal ho, wapas aaiye ga.",
        QueryLanguage.UR: "اللہ حافظ! جب بھی ٹیکس کا کوئی سوال ہو، واپس آئیے گا۔",
    },
}

_URDU_PHRASES = frozenset(
    phrase for phrases in _PHRASES.values() for phrase in phrases if not phrase.isascii()
)
_ROMAN_URDU_WORDS = frozenset(
    {
        "salam",
        "salaam",
        "slam",
        "assalam",
        "asalam",
        "alaikum",
        "assalamualaikum",
        "aoa",
        "adaab",
        "kya",
        "haal",
        "kaise",
        "ho",
        "kesay",
        "kaisay",
        "hain",
        "shukriya",
        "shukria",
        "bohat",
        "jazakallah",
        "jazak",
        "allah",
        "tum",
        "aap",
        "kar",
        "sakte",
        "kaun",
        "kon",
        "hafiz",
        "khuda",
    }
)


def _normal(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(_STRETCHED.sub(r"\1", folded).split())


def small_talk(text: str) -> SmallTalk | None:
    """The kind of small talk ``text`` is, or None if it is anything more."""
    if len(text) > MAX_SMALL_TALK_CHARS:
        return None
    parts = [" ".join(_NOISE.sub(" ", part).split()) for part in _SEPARATORS.split(_normal(text))]
    kinds = [_LOOKUP.get(part) for part in parts if part]
    if not kinds or any(kind is None for kind in kinds):
        return None
    # "Hi, what can you do?" is a help request; "thanks, bye" is a goodbye.
    for kind in (SmallTalk.HELP, SmallTalk.BYE, SmallTalk.THANKS, SmallTalk.GREETING):
        if kind in kinds:
            return kind
    return None


def small_talk_language(text: str) -> QueryLanguage:
    """Urdu script, Roman Urdu phrases, or English."""
    normal = _normal(text)
    if any(phrase in normal for phrase in _URDU_PHRASES) or any("؀" <= ch <= "ۿ" for ch in normal):
        return QueryLanguage.UR
    words = set(_NOISE.sub(" ", normal).split())
    return QueryLanguage.ROMAN_UR if words & _ROMAN_URDU_WORDS else QueryLanguage.EN


def small_talk_reply(kind: SmallTalk, language: QueryLanguage) -> str:
    """FinBot's fixed reply to ``kind``, in ``language``."""
    return _REPLIES[kind][language]
