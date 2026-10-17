"""The entity labels GLiNER is trained and queried with.

They must be exactly the labels the production masker asks for
(``finbot.services.document_intelligence.pii_masker.GLINER_LABELS``); a test
keeps the two in step, so a fine-tuned model is never trained on one
vocabulary and queried with another.
"""

from __future__ import annotations

# Placeholder kind in the templates -> the GLiNER label.
LABELS: dict[str, str] = {
    "name": "person",
    "cnic": "national identity card number",
    "ntn": "tax identification number",
    "iban": "bank account number",
    "email": "email address",
    "phone": "phone number",
    "address": "address",
}
ENTITY_KINDS = tuple(LABELS)
LANGUAGES = ("EN", "UR", "ROMAN_UR")
# GLiNER's own word splitter; spans are counted in these words.
WORD_PATTERN = r"\w+(?:[-_]\w+)*|\S"
# The base model scores spans of at most this many words.
MAX_SPAN_WORDS = 12
# The production masker's decision threshold.
THRESHOLD = 0.3
