"""Salary tax, tax year 2025 (1 July 2024 - 30 June 2025), version 1.

Encodes, from the Income Tax Ordinance, 2001 as amended up to 30.06.2024:

* First Schedule, Part I, Division I, clause (2) - the salaried individuals'
  table as substituted by the Finance Act, 2024
  (knowledge base: ITO2001-SCH1-P1-DIV1-CL2-TY2025);
* section 4(4AB), added by the Finance Act, 2024 - a surcharge of ten
  percent of that tax for every individual where taxable income exceeds ten
  million rupees (ITO2001-S4AB-SURCHARGE-TY2025). The lower nine percent for
  salaried individuals came only with the Finance Act, 2025.

Never edit this file to change the law: a new law is a new version in a new file.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D  # noqa: N817 - the rate tables read better

from finbot.services.reasoning.rules.base import SalaryTaxRule, Slab, WorkedCase

RULE = SalaryTaxRule(
    rule_id="salary_tax",
    version="ty2025_v1",
    tax_year=2025,
    effective_from=date(2024, 7, 1),
    effective_to=date(2025, 6, 30),
    provisions=("ITO2001-SCH1-P1-DIV1-CL2-TY2025", "ITO2001-S4AB-SURCHARGE-TY2025"),
    source="Income Tax Ordinance, 2001 (amended up to 30.06.2024)",
    slabs=(
        Slab(D(0), D(600_000), D(0), D(0)),
        Slab(D(600_000), D(1_200_000), D(0), D("0.05")),
        Slab(D(1_200_000), D(2_200_000), D(30_000), D("0.15")),
        Slab(D(2_200_000), D(3_200_000), D(180_000), D("0.25")),
        Slab(D(3_200_000), D(4_100_000), D(430_000), D("0.30")),
        Slab(D(4_100_000), None, D(700_000), D("0.35")),
    ),
    surcharge_rate=D("0.10"),
    surcharge_threshold=D(10_000_000),
    cases=(
        WorkedCase(D(0), D("0.00"), "no income, no tax"),
        WorkedCase(D(600_000), D("0.00"), "top of the 0% slab"),
        WorkedCase(D(1_200_000), D("30000.00"), "5% x 600,000"),
        WorkedCase(D(2_200_000), D("180000.00"), "30,000 + 15% x 1,000,000"),
        WorkedCase(D(3_200_000), D("430000.00"), "180,000 + 25% x 1,000,000"),
        WorkedCase(D(3_600_000), D("550000.00"), "430,000 + 30% x 400,000 (the demo salary)"),
        WorkedCase(D(4_100_000), D("700000.00"), "430,000 + 30% x 900,000"),
        WorkedCase(
            D(10_000_000),
            D("2765000.00"),
            "700,000 + 35% x 5,900,000; no surcharge at exactly ten million",
        ),
        WorkedCase(
            D(12_000_000),
            D("3811500.00"),
            "700,000 + 35% x 7,900,000 = 3,465,000, plus 10% surcharge 346,500",
        ),
    ),
)
