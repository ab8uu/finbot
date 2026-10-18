"""Ground truth and test inputs that accompany the rendered demo fixtures.

The manifest is what later milestones assert against: extraction accuracy (M2),
the planted discrepancies (M3), cited provisions and the support verdict (M5).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from scripts import demo_fixture_data as data

Box = dict[str, float]

ANNUAL_SALARY_FOR_CALCULATION = Decimal("3600000.00")
# Hand-derived from the OFFICIAL tables in corpus/provisions.json, arithmetic shown,
# so M5 has an oracle that does not come from the code under test.
EXPECTED_CALCULATIONS = (
    {
        "tax_year": 2026,
        "effective_date": "2026-06-30",
        "provision_id": "ITO2001-SCH1-P1-DIV1-CL2-TY2026",
        "expected_tax": "466000.00",
        "derivation": "slab 5: 346,000 + 30% x (3,600,000 - 3,200,000) = 346,000 + 120,000",
    },
    {
        "tax_year": 2027,
        "effective_date": "2027-06-30",
        "provision_id": "ITO2001-SCH1-P1-DIV1-CL2-TY2027",
        "expected_tax": "416000.00",
        "derivation": "slab 5: 316,000 + 25% x (3,600,000 - 3,200,000) = 316,000 + 100,000",
    },
)


def _ground_truth() -> dict[str, str]:
    return {
        "employer_name": data.EMPLOYER_NAME,
        "employer_ntn": data.EMPLOYER_NTN,
        "employee_name": data.EMPLOYEE_NAME,
        "employee_cnic": data.EMPLOYEE_CNIC,
        "employee_ntn": data.EMPLOYEE_NTN,
        "designation": data.EMPLOYEE_DESIGNATION,
        "employee_number": data.EMPLOYEE_NUMBER,
        "employee_iban": data.EMPLOYEE_IBAN,
        "tax_year": str(data.TAX_YEAR),
        "total_gross_salary": str(data.TOTAL_GROSS),
        "total_tax_deducted": str(data.TOTAL_TAX),
        "total_net_paid": str(data.TOTAL_NET),
        "issue_date": data.ISSUE_DATE.isoformat(),
    }


def _planted_discrepancies() -> list[dict[str, str]]:
    certified_march = next(m.net for m in data.SALARY_MONTHS if m.label == data.SHORT_PAID_MONTH)
    return [
        {
            "finding_type": "MISSING",
            "month": data.MISSING_SALARY_MONTH,
            "explanation": "Certificate lists salary for this month; no bank credit exists.",
        },
        {
            "finding_type": "INCONSISTENT_AMOUNT",
            "month": data.SHORT_PAID_MONTH,
            "certified_net": str(certified_march),
            "credited": str(data.SHORT_PAID_AMOUNT),
            "explanation": "Bank credit is Rs. 10,000 less than the certified net pay.",
        },
        {
            "finding_type": "DUPLICATE",
            "month": data.DUPLICATED_MONTH,
            "explanation": "Same salary credit, same reference, appears twice.",
        },
        {
            "finding_type": "NAME_VARIATION_NOT_A_DISCREPANCY",
            "certificate_name": data.EMPLOYER_NAME,
            "statement_name": data.EMPLOYER_NAME_ON_BANK_STATEMENT,
            "explanation": "Must still MATCH via fuzzy matching; exact matching alone misses it.",
        },
    ]


def build_manifest(regions: dict[str, dict[str, Box]]) -> dict[str, Any]:
    """Everything a test needs to know about the generated fixtures."""
    return {
        "synthetic": True,
        "seed": data.SEED,
        "generator": "backend/scripts/generate_demo_fixtures.py",
        "salary_certificate": {
            "tax_year": data.TAX_YEAR,
            "variants": [
                {"language": "EN", "file": "documents/salary_certificate_en.pdf"},
                {"language": "UR", "file": "documents/salary_certificate_ur.png"},
                {"language": "ROMAN_UR", "file": "documents/salary_certificate_roman_ur.jpg"},
            ],
            "ground_truth": _ground_truth(),
            "monthly": [
                {"month": m.label, "gross": str(m.gross), "tax": str(m.tax), "net": str(m.net)}
                for m in data.SALARY_MONTHS
            ],
            "low_confidence_field": data.LOW_CONFIDENCE_FIELD,
            "source_regions_px": regions,
            "source_regions_note": "Measured on the clean render before skew; "
            "+/- 15 px on the scan.",
        },
        "bank_statement": {
            "file": "transactions/bank_statement_ty2026.csv",
            "suggested_mapping": {
                "date": "Transaction Date",
                "description": "Narration",
                "amount": "Amount (PKR)",
                "counterparty": "Counterparty",
                "reference": "Reference",
                "category": "Category",
            },
            "date_format": "DD/MM/YYYY",
            "planted_discrepancies": _planted_discrepancies(),
        },
        "calculation": {
            "rule": "salary_tax",
            "annual_taxable_salary": str(ANNUAL_SALARY_FOR_CALCULATION),
            "expected": list(EXPECTED_CALCULATIONS),
        },
    }


def build_pii_samples() -> dict[str, Any]:
    """Text in all three languages with every identifier that must never leave the platform."""
    identifiers = [
        {"type": "NAME", "value": data.EMPLOYEE_NAME},
        {"type": "CNIC", "value": data.EMPLOYEE_CNIC},
        {"type": "NTN", "value": data.EMPLOYEE_NTN},
        {"type": "ACCOUNT", "value": data.EMPLOYEE_IBAN},
        {"type": "EMAIL", "value": data.EMPLOYEE_EMAIL},
        {"type": "PHONE", "value": data.EMPLOYEE_PHONE},
    ]
    urdu_identifiers = [{"type": "NAME", "value": data.EMPLOYEE_NAME_UR}, *identifiers[1:]]
    return {
        "purpose": "Inputs for the no-PII-leaves test (brief section 9): none of these values "
        "may appear in any payload sent to ILlmService or the embedding client.",
        "samples": [
            {
                "language": "EN",
                "text": f"My name is {data.EMPLOYEE_NAME}, CNIC {data.EMPLOYEE_CNIC}, NTN "
                f"{data.EMPLOYEE_NTN}. My salary is credited to {data.EMPLOYEE_IBAN}. Contact "
                f"me at {data.EMPLOYEE_EMAIL} or {data.EMPLOYEE_PHONE}. How much tax applies?",
                "identifiers": identifiers,
            },
            {
                "language": "UR",
                "text": f"میرا نام {data.EMPLOYEE_NAME_UR} ہے، شناختی کارڈ نمبر "
                f"{data.EMPLOYEE_CNIC} اور این ٹی این {data.EMPLOYEE_NTN} ہے۔ میری تنخواہ "
                f"اکاؤنٹ {data.EMPLOYEE_IBAN} میں آتی ہے۔ رابطہ: {data.EMPLOYEE_EMAIL} یا "
                f"{data.EMPLOYEE_PHONE}۔ مجھ پر کتنا ٹیکس لگے گا؟",
                "identifiers": urdu_identifiers,
            },
            {
                "language": "ROMAN_UR",
                "text": f"Mera naam {data.EMPLOYEE_NAME} hai, mera CNIC {data.EMPLOYEE_CNIC} aur "
                f"NTN {data.EMPLOYEE_NTN} hai. Meri tankhwah {data.EMPLOYEE_IBAN} account mein "
                f"aati hai. Mujh se {data.EMPLOYEE_EMAIL} ya {data.EMPLOYEE_PHONE} par rabta "
                "karein. Mujh par kitna tax lagega?",
                "identifiers": identifiers,
            },
        ],
    }


def build_questions() -> dict[str, Any]:
    """The demo questions and the verdicts brief section 1 requires them to produce."""
    return {
        "equivalence_rule": "Answers in EN, UR and ROMAN_UR are equivalent when they cite the "
        "same set of provisions and carry the same support status; wording may differ.",
        "supported": {
            "tax_year": data.TAX_YEAR,
            "expected_support_status": "SUPPORTED",
            "expected_outcome": "ANSWERED",
            "expected_provisions": [
                "ITO2001-S12-SALARY",
                "ITO2001-S149-1-SALARY-WITHHOLDING",
                "ITO2001-SCH1-P1-DIV1-CL2-TY2026",
            ],
            "variants": {
                "EN": "How is income tax on my salary worked out for tax year 2026, and who "
                "deducts it?",
                "UR": "ٹیکس سال 2026 کے لیے میری تنخواہ پر انکم ٹیکس کیسے لگایا جاتا ہے، اور "
                "اسے کون منہا کرتا ہے؟",
                "ROMAN_UR": "Tax saal 2026 ke liye meri tankhwah par income tax kaise lagta hai, "
                "aur isay kaun kaat'ta hai?",
            },
        },
        "unsupported": {
            "tax_year": data.TAX_YEAR,
            "expected_support_status": "ESCALATED",
            "expected_outcome": "ESCALATED_UNSUPPORTED",
            "why": "Retrieval returns the salary provisions, but they are tax law: none says "
            "when an employer may reduce pay, and the Income Tax Ordinance does not address it, "
            "so no generated answer may be shown.",
            "variants": {
                "EN": "My employer cut my salary in tax year 2026 without any notice. Is my "
                "employer allowed to do that?",
            },
        },
    }
