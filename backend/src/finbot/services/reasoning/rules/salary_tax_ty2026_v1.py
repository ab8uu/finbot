"""Salary tax, tax year 2026 (1 July 2025 - 30 June 2026), version 1.

Encodes, from the Income Tax Ordinance, 2001 as amended up to 31.07.2025:

* First Schedule, Part I, Division I, clause (2) - the salaried individuals'
  table as substituted by the Finance Act, 2025
  (knowledge base: ITO2001-SCH1-P1-DIV1-CL2-TY2026);
* section 4AB - for an individual with salary income, a surcharge of nine
  percent of that tax where taxable income exceeds ten million rupees
  (ITO2001-S4AB-SURCHARGE-TY2026).

Never edit this file to change the law: a new law is a new version in a new file.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D  # noqa: N817 - the rate tables read better

from finbot.services.reasoning.rules.base import SalaryTaxRule, Slab, WorkedCase

RULE = SalaryTaxRule(
    rule_id="salary_tax",
    version="ty2026_v1",
    tax_year=2026,
    effective_from=date(2025, 7, 1),
    effective_to=date(2026, 6, 30),
    provisions=("ITO2001-SCH1-P1-DIV1-CL2-TY2026", "ITO2001-S4AB-SURCHARGE-TY2026"),
    source="Income Tax Ordinance, 2001 (amended up to 31.07.2025)",
    slabs=(
        Slab(D(0), D(600_000), D(0), D(0)),
        Slab(D(600_000), D(1_200_000), D(0), D("0.01")),
        Slab(D(1_200_000), D(2_200_000), D(6_000), D("0.11")),
        Slab(D(2_200_000), D(3_200_000), D(116_000), D("0.23")),
        Slab(D(3_200_000), D(4_100_000), D(346_000), D("0.30")),
        Slab(D(4_100_000), None, D(616_000), D("0.35")),
    ),
    surcharge_rate=D("0.09"),
    surcharge_threshold=D(10_000_000),
    cases=(
        WorkedCase(D(0), D("0.00"), "no income, no tax"),
        WorkedCase(D(600_000), D("0.00"), "top of the 0% slab"),
        WorkedCase(D(600_001), D("0.01"), "1% of Rs. 1 above 600,000"),
        WorkedCase(D(1_200_000), D("6000.00"), "1% x 600,000"),
        WorkedCase(D(2_200_000), D("116000.00"), "6,000 + 11% x 1,000,000"),
        WorkedCase(D(3_200_000), D("346000.00"), "116,000 + 23% x 1,000,000"),
        WorkedCase(D(3_600_000), D("466000.00"), "346,000 + 30% x 400,000 (the demo salary)"),
        WorkedCase(D(4_100_000), D("616000.00"), "346,000 + 30% x 900,000"),
        WorkedCase(
            D(10_000_000),
            D("2681000.00"),
            "616,000 + 35% x 5,900,000; no surcharge at exactly ten million",
        ),
        WorkedCase(
            D(12_000_000),
            D("3685290.00"),
            "616,000 + 35% x 7,900,000 = 3,381,000, plus 9% surcharge 304,290",
        ),
    ),
)
