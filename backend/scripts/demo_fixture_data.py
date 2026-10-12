"""The single source of truth for the synthetic demo fixtures.

Every name, identifier and amount here is INVENTED (SRS section 3.3, NFR-PRI-04).
Identity numbers are chosen so they cannot belong to anyone:

* CNIC- and NTN-shaped numbers start with ``0``; the first CNIC digit is a
  province code and ``0`` is not one of them.
* The IBAN has check digits ``00``, which the ISO 13616 checksum can never
  produce, so it is not a valid account anywhere.
* Email addresses use the reserved ``.test`` top-level domain (RFC 2606).

Amounts are ``Decimal`` built from strings - never floats, not even in fixtures.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

SEED = 20261012
TAX_YEAR = 2026
TAX_YEAR_START = date(2025, 7, 1)
TAX_YEAR_END = date(2026, 6, 30)
ISSUE_DATE = date(2026, 7, 15)

EMPLOYER_NAME = "Zarnab Textile Mills (Private) Limited"
EMPLOYER_NAME_UR = "زرناب ٹیکسٹائل ملز (پرائیویٹ) لمیٹڈ"
EMPLOYER_NAME_ON_BANK_STATEMENT = "ZARNAB TEXTILE MILLS PVT LTD"  # planted name variation
EMPLOYER_ADDRESS = "Plot 14-B, Industrial Estate Phase II, Faisalabad"
EMPLOYER_NTN = "0912345-7"

EMPLOYEE_NAME = "Areeb Nawaz Khokhar"
EMPLOYEE_NAME_UR = "عریب نواز کھوکھر"
EMPLOYEE_CNIC = "03520-7718492-5"
EMPLOYEE_NTN = "0718492-6"
EMPLOYEE_NUMBER = "ZTM-0457"
EMPLOYEE_DESIGNATION = "Senior Quality Analyst"
EMPLOYEE_DESIGNATION_UR = "سینئر کوالٹی اینالسٹ"
EMPLOYEE_IBAN = "PK00ZZZB0000001234567890"
EMPLOYEE_EMAIL = "areeb.khokhar@example.test"
EMPLOYEE_PHONE = "0300-5550147"

MONTHLY_GROSS = Decimal("300000.00")
MONTHLY_TAX = Decimal("38834.00")
JUNE_TAX = Decimal("38826.00")  # rounding remainder lands in the last month

# The field the demo user corrects (UC-06): the scan smudges it on purpose.
LOW_CONFIDENCE_FIELD = "total_tax_deducted"


@dataclass(frozen=True, slots=True)
class SalaryMonth:
    """One row of the certificate's monthly table."""

    year: int
    month: int
    gross: Decimal
    tax: Decimal

    @property
    def net(self) -> Decimal:
        """Net pay credited to the employee's bank account."""
        return self.gross - self.tax

    @property
    def label(self) -> str:
        """Month key used in references, e.g. ``2025-07``."""
        return f"{self.year:04d}-{self.month:02d}"


def build_salary_months() -> list[SalaryMonth]:
    """July 2025 to June 2026 - the twelve months of tax year 2026."""
    months: list[SalaryMonth] = []
    for offset in range(12):
        month_index = TAX_YEAR_START.month - 1 + offset
        year = TAX_YEAR_START.year + month_index // 12
        month = month_index % 12 + 1
        tax = JUNE_TAX if month == TAX_YEAR_END.month else MONTHLY_TAX
        months.append(SalaryMonth(year=year, month=month, gross=MONTHLY_GROSS, tax=tax))
    return months


SALARY_MONTHS = build_salary_months()
TOTAL_GROSS = sum((m.gross for m in SALARY_MONTHS), Decimal("0.00"))
TOTAL_TAX = sum((m.tax for m in SALARY_MONTHS), Decimal("0.00"))
TOTAL_NET = TOTAL_GROSS - TOTAL_TAX

# --- Discrepancies planted in the bank statement (FR-REC-03 classes) ----------
MISSING_SALARY_MONTH = "2025-11"
SHORT_PAID_MONTH = "2026-03"
SHORT_PAID_AMOUNT = Decimal("251166.00")  # Rs. 10,000 less than the certified net
DUPLICATED_MONTH = "2026-01"

MONTH_NAMES_EN = (
    "July", "August", "September", "October", "November", "December",
    "January", "February", "March", "April", "May", "June",
)  # fmt: skip
MONTH_NAMES_UR = (
    "جولائی", "اگست", "ستمبر", "اکتوبر", "نومبر", "دسمبر",
    "جنوری", "فروری", "مارچ", "اپریل", "مئی", "جون",
)  # fmt: skip
MONTH_NAMES_ROMAN_UR = (
    "Julai", "Agast", "Sitambar", "Aktoobar", "Nawambar", "Disambar",
    "Janwari", "Farwari", "March", "April", "Mayi", "Joon",
)  # fmt: skip


def format_rupees(amount: Decimal) -> str:
    """Certificate style: thousands separators, no paisa (``300,000``)."""
    return f"{amount:,.0f}"


def format_statement_amount(amount: Decimal) -> str:
    """Bank-statement style: thousands separators and paisa (``261,166.00``)."""
    return f"{amount:,.2f}"
