from __future__ import annotations

import pytest

from finbot.domain.enums import QueryLanguage
from finbot.services.reasoning.router import detect_language, route, tax_year_in


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("How is income tax on my salary worked out?", QueryLanguage.EN),
        ("میری تنخواہ پر انکم ٹیکس کیسے لگتا ہے؟", QueryLanguage.UR),
        ("Meri tankhwah par income tax kaise lagta hai?", QueryLanguage.ROMAN_UR),
        ("Kya mera employer tax kaat sakta hai?", QueryLanguage.ROMAN_UR),
        ("Tax?", QueryLanguage.EN),
        ("کیا pension fund میں contribution پر tax credit ملتا ہے؟", QueryLanguage.UR),
        ("return kab tak file krni hy salary walon ne", QueryLanguage.ROMAN_UR),
        ("Mera employer har month salary se tax deduct karta hai", QueryLanguage.ROMAN_UR),
        ("wat r the tax slabs for salried ppl in 2027", QueryLanguage.EN),
    ],
)
def test_the_language_is_detected(text: str, language: QueryLanguage) -> None:
    assert detect_language(text) is language


@pytest.mark.parametrize(
    ("text", "year"),
    [
        ("salary tax for tax year 2026", 2026),
        ("Tax saal 2027 ke liye", 2027),
        ("ٹیکس سال ۲۰۲۶ کے لیے", 2026),
        ("TY2027 slabs", 2027),
        ("I earned Rs 2026 bonus", None),
        ("no year here", None),
        ("tax year 2001", None),
    ],
)
def test_a_tax_year_is_found_only_next_to_tax_year_words(text: str, year: int | None) -> None:
    assert tax_year_in(text) == year


def test_the_selected_tax_year_wins_over_the_one_written() -> None:
    assert route("tax year 2027 slabs", selected_tax_year=2026).tax_year == 2026
    assert route("tax year 2027 slabs").tax_year == 2027


@pytest.mark.parametrize(
    ("text", "wants"),
    [
        ("How much tax will I pay on 3.6 million?", True),
        ("Tax saal 2026 mein kitna tax banta hai?", True),
        ("میری تنخواہ پر کتنا ٹیکس بنتا ہے؟", True),
        ("Who deducts tax from my salary?", False),
    ],
)
def test_a_request_for_a_figure_is_recognised(text: str, wants: bool) -> None:
    assert route(text).wants_calculation is wants
