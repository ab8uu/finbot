"""Salary tax, tax year 2024 (1 July 2023 - 30 June 2024), version 1.

Encodes, from the Income Tax Ordinance, 2001 as amended up to 30.06.2023:

* First Schedule, Part I, Division I, clause (2) - the salaried individuals'
  table as substituted by the Finance Act, 2023
  (knowledge base: ITO2001-SCH1-P1-DIV1-CL2-TY2024).

There was no surcharge on individuals in tax year 2024: section 4AB was
added by the Finance Act, 2024.

Never edit this file to change the law: a new law is a new version in a new file.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D  # noqa: N817 - the rate tables read better

from finbot.services.reasoning.rules.base import SalaryTaxRule, Slab, WorkedCase

RULE = SalaryTaxRule(
    rule_id="salary_tax",
    version="ty2024_v1",
    tax_year=2024,
    effective_from=date(2023, 7, 1),
    effective_to=date(2024, 6, 30),
    provisions=("ITO2001-SCH1-P1-DIV1-CL2-TY2024",),
    source="Income Tax Ordinance, 2001 (amended up to 30.06.2023)",
    slabs=(
        Slab(D(0), D(600_000), D(0), D(0)),
        Slab(D(600_000), D(1_200_000), D(0), D("0.025")),
        Slab(D(1_200_000), D(2_400_000), D(15_000), D("0.125")),
        Slab(D(2_400_000), D(3_600_000), D(165_000), D("0.225")),
        Slab(D(3_600_000), D(6_000_000), D(435_000), D("0.275")),
        Slab(D(6_000_000), None, D(1_095_000), D("0.35")),
    ),
    cases=(
        WorkedCase(D(0), D("0.00"), "no income, no tax"),
        WorkedCase(D(600_000), D("0.00"), "top of the 0% slab"),
        WorkedCase(D(1_200_000), D("15000.00"), "2.5% x 600,000"),
        WorkedCase(D(2_400_000), D("165000.00"), "15,000 + 12.5% x 1,200,000"),
        WorkedCase(D(3_600_000), D("435000.00"), "165,000 + 22.5% x 1,200,000 (the demo salary)"),
        WorkedCase(D(6_000_000), D("1095000.00"), "435,000 + 27.5% x 2,400,000"),
        WorkedCase(D(12_000_000), D("3195000.00"), "1,095,000 + 35% x 6,000,000; no surcharge"),
    ),
)
