"""Words that refer to a person without identifying anyone: "I", "my employer", "salaried person".

GLiNER, asked to find people, also tags references like these. Measured on
129 tax questions in three languages, 42 had such a span masked as ``[NAME]``
and none of them named anyone. "What are the slabs for [NAME]?" loses exactly
the words the question turns on, so retrieval and drafting fail on it
(docs/decisions.md, M5).

A NAME span is therefore dropped only when EVERY word in it is generic: a
pronoun, a role, a relation or a determiner, in English, Roman Urdu or Urdu,
or a misspelling of one ("employr", "salried"). A span with any other word
in it - "my colleague Asad" - is still masked whole, so this can only ever
un-mask words that identify nobody. Common surnames that are also ordinary
words (Malik, Dar, Shaikh, Mirza, Chaudhry) are deliberately absent; Urdu
مالک ("owner") is present because the surname is spelt ملک.
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz

# Misspellings of a generic word this close (0-100), five letters or longer, count as it.
SPELLING_SIMILARITY = 85
MIN_FUZZY_LENGTH = 5

_WORDS = frozenset(
    """
    i me my mine myself you your yours we us our he him his she her they them their
    a an the this that these those any some every each one someone somebody anyone
    person persons people ppl individual individuals salaried salary taxpayer taxpayers
    employer employers employee employees company companies firm boss manager owner
    colleague colleagues coworker friend cousin brother sister father mother dad mom
    mum parents husband wife son daughter uncle aunt driver maid servant landlord tenant
    government commissioner officer bank
    main mein mujhe mujh mera meri mere hum hamara hamari tum tumhara aap apna apni apne
    woh wo yeh ye unka unki iska uska kisi koi har ek
    shakhs shaks afraad fard tankhwah tankhwa tankha tankhah daar wala wale wali
    mulazim mulazmeen dost abbu ammi abba amma bhai behan beta beti chacha mamu
    میں مجھے مجھ جس جو میرا میری میرے ہم ہمارا ہماری آپ تم وہ یہ ان اس کسی کوئی ہر ایک
    شخص افراد فرد تنخواہ دار والا والے والی آجر آجرین ملازم ملازمین کمپنی ڈرائیور
    والد والدہ ابو امی بھائی بہن بیٹا بیٹی شوہر بیوی مالک صاحب دوست
    """.split()  # noqa: SIM905 - three languages' word lists read better as text
)
_LONG_WORDS = tuple(word for word in _WORDS if len(word) >= MIN_FUZZY_LENGTH)
_TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)


def _generic(word: str) -> bool:
    if word in _WORDS:
        return True
    if len(word) < MIN_FUZZY_LENGTH:
        return False
    return any(fuzz.ratio(word, known) >= SPELLING_SIMILARITY for known in _LONG_WORDS)


def is_generic_reference(span_text: str) -> bool:
    """True when the span names nobody: every word in it is generic."""
    words = _TOKEN.findall(span_text.casefold())
    return bool(words) and all(_generic(word) for word in words)
