"""Salary tax, tax year 2023 (1 July 2022 - 30 June 2023), version 1.

Encodes, from the Income Tax Ordinance, 2001 as amended up to 30.06.2022:

* First Schedule, Part I, Division I, clause (2) - the salaried individuals'
  table as substituted by the Finance Act, 2022
  (knowledge base: ITO2001-SCH1-P1-DIV1-CL2-TY2023).

There was no surcharge on individuals in tax year 2023: section 4AB was
added by the Finance Act, 2024.

Never edit this file to change the law: a new law is a new version in a new file.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D  # noqa: N817 - the rate tables read better

from finbot.services.reasoning.rules.base import SalaryTaxRule, Slab, WorkedCase

RULE = SalaryTaxRule(
    rule_id="salary_tax",
    version="ty2023_v1",
    tax_year=2023,
    effective_from=date(2022, 7, 1),
    effective_to=date(2023, 6, 30),
    provisions=("ITO2001-SCH1-P1-DIV1-CL2-TY2023",),
    source="Income Tax Ordinance, 2001 (amended up to 30.06.2022)",
    slabs=(
        Slab(D(0), D(600_000), D(0), D(0)),
        Slab(D(600_000), D(1_200_000), D(0), D("0.025")),
        Slab(D(1_200_000), D(2_400_000), D(15_000), D("0.125")),
        Slab(D(2_400_000), D(3_600_000), D(165_000), D("0.20")),
        Slab(D(3_600_000), D(6_000_000), D(405_000), D("0.25")),
        Slab(D(6_000_000), D(12_000_000), D(1_005_000), D("0.325")),
        Slab(D(12_000_000), None, D(2_955_000), D("0.35")),
    ),
    cases=(
        WorkedCase(D(0), D("0.00"), "no income, no tax"),
        WorkedCase(D(600_000), D("0.00"), "top of the 0% slab"),
        WorkedCase(D(1_200_000), D("15000.00"), "2.5% x 600,000"),
        WorkedCase(D(2_400_000), D("165000.00"), "15,000 + 12.5% x 1,200,000"),
        WorkedCase(D(3_600_000), D("405000.00"), "165,000 + 20% x 1,200,000 (the demo salary)"),
        WorkedCase(D(6_000_000), D("1005000.00"), "405,000 + 25% x 2,400,000"),
        WorkedCase(D(12_000_000), D("2955000.00"), "1,005,000 + 32.5% x 6,000,000"),
        WorkedCase(D(15_000_000), D("4005000.00"), "2,955,000 + 35% x 3,000,000; no surcharge"),
    ),
)
