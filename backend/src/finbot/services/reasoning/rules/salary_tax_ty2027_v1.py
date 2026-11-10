"""Salary tax, tax year 2027 (1 July 2026 - 30 June 2027), version 1.

Encodes, from the Income Tax Ordinance, 2001 as amended up to 30.06.2026:

* First Schedule, Part I, Division I, clause (2) - the salaried individuals'
  table as substituted by the Finance Act, 2026
  (knowledge base: ITO2001-SCH1-P1-DIV1-CL2-TY2027);
* section 4AB - the Finance Act, 2026 removed the surcharge for an
  individual with salary income (ITO2001-S4AB-SURCHARGE-TY2027).

Never edit this file to change the law: a new law is a new version in a new file.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D  # noqa: N817 - the rate tables read better

from finbot.services.reasoning.rules.base import SalaryTaxRule, Slab, WorkedCase

RULE = SalaryTaxRule(
    rule_id="salary_tax",
    version="ty2027_v1",
    tax_year=2027,
    effective_from=date(2026, 7, 1),
    effective_to=date(2027, 6, 30),
    provisions=("ITO2001-SCH1-P1-DIV1-CL2-TY2027", "ITO2001-S4AB-SURCHARGE-TY2027"),
    source="Income Tax Ordinance, 2001 (amended up to 30.06.2026)",
    slabs=(
        Slab(D(0), D(600_000), D(0), D(0)),
        Slab(D(600_000), D(1_200_000), D(0), D("0.01")),
        Slab(D(1_200_000), D(2_200_000), D(6_000), D("0.11")),
        Slab(D(2_200_000), D(3_200_000), D(116_000), D("0.20")),
        Slab(D(3_200_000), D(4_100_000), D(316_000), D("0.25")),
        Slab(D(4_100_000), D(5_600_000), D(541_000), D("0.29")),
        Slab(D(5_600_000), D(7_000_000), D(976_000), D("0.32")),
        Slab(D(7_000_000), None, D(1_424_000), D("0.35")),
    ),
    cases=(
        WorkedCase(D(0), D("0.00"), "no income, no tax"),
        WorkedCase(D(600_000), D("0.00"), "top of the 0% slab"),
        WorkedCase(D(1_200_000), D("6000.00"), "1% x 600,000"),
        WorkedCase(D(2_200_000), D("116000.00"), "6,000 + 11% x 1,000,000"),
        WorkedCase(D(3_200_000), D("316000.00"), "116,000 + 20% x 1,000,000"),
        WorkedCase(D(3_600_000), D("416000.00"), "316,000 + 25% x 400,000 (the demo salary)"),
        WorkedCase(D(4_100_000), D("541000.00"), "316,000 + 25% x 900,000"),
        WorkedCase(D(5_600_000), D("976000.00"), "541,000 + 29% x 1,500,000"),
        WorkedCase(D(7_000_000), D("1424000.00"), "976,000 + 32% x 1,400,000"),
        WorkedCase(
            D(12_000_000), D("3174000.00"), "1,424,000 + 35% x 5,000,000; no salaried surcharge"
        ),
    ),
)
