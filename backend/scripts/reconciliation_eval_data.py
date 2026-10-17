"""A seeded, synthetic reconciliation set with known answers (UC-08 Qualities).

Each case is one person: a salary certificate for TY2026 and a bank
statement for the same year. The statement pays most months, in the ways a
real statement varies - the employer's exact name, its legal form written
differently, a misread letter, an abbreviation, the name in Urdu script or
in Roman Urdu, or no name at all ("PAYROLL CREDIT") - and plants the
discrepancies the engine must find: missing months, wrong amounts and
duplicate credits. Around every salary sit transfers, refunds and debits,
including credits of exactly the certified amount from someone else.

Every employer, person and amount is invented (SRS NFR-PRI-04). The answer
key says which record pays which month; a duplicate's copy also counts.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from finbot.domain.salary_certificate import NET, monthly_field, tax_year_periods
from finbot.services.reconciliation.certificate_figures import (
    CertificateFigures,
    certificate_figures,
)
from finbot.services.reconciliation.matching import CandidateRecord, entry_ref

SEED = 20261014
TAX_YEAR = 2026


@dataclass(frozen=True, slots=True)
class Employer:
    """An invented employer and the ways a statement may name it."""

    legal_name: str
    statement_name: str
    abbreviation: str
    urdu: str
    roman_urdu: str


EMPLOYERS = (
    Employer(
        "Zarnab Textile Mills (Private) Limited",
        "ZARNAB TEXTILE MILLS PVT LTD",
        "ZTM",
        "زرناب ٹیکسٹائل ملز",
        "zarnab textile mills",
    ),
    Employer(
        "Kohsaar Cement Works Limited",
        "KOHSAAR CEMENT WORKS LTD",
        "KCW",
        "کوہسار سیمنٹ ورکس",
        "kohsaar cement works",
    ),
    Employer(
        "Rawalgarh Software House (Pvt.) Ltd.",
        "RAWALGARH SOFTWARE HOUSE PRIVATE LIMITED",
        "RSH",
        "راولگڑھ سافٹ ویئر ہاؤس",
        "rawalgarh software house",
    ),
    Employer(
        "Indravati Foods Limited",
        "INDRAVATI FOODS LIMITED",
        "IFL",
        "اندراوتی فوڈز",
        "indravati foods",
    ),
    Employer(
        "Margalgah Pharmaceuticals (Private) Limited",
        "MARGALGAH PHARMACEUTICALS PVT LTD",
        "MGP",
        "مارگلگاہ فارماسیوٹیکلز",
        "margalgah pharma",
    ),
    Employer(
        "Chenabpur Logistics Limited",
        "CHENABPUR LOGISTICS LTD",
        "CPL",
        "چناب پور لاجسٹکس",
        "chenabpur logistics",
    ),
)
NARRATION_STYLES = (
    ("exact", 0.20),
    ("legal_form", 0.25),
    ("misread", 0.10),
    ("abbreviation", 0.10),
    ("urdu", 0.15),
    ("roman_urdu", 0.10),
    ("payroll", 0.10),
)
PEOPLE = ("AHMED RAZA", "SANA IQBAL", "BILAL AKHTAR", "HINA SHAH", "USMAN TARIQ", "AYESHA MALIK")
MERCHANTS = ("DARAZ", "FOODPANDA", "K-ELECTRIC", "SUI GAS", "PTCL", "JAZZ")
MISSING_MONTH_RATE = 0.08
WRONG_AMOUNT_RATE = 0.12
DUPLICATE_RATE = 0.05
HARD_NEGATIVE_RATE = 0.10
# Of the noise around the salary: card purchases, cash, incoming transfers; the rest refunds.
PURCHASE_SHARE, CASH_SHARE, TRANSFER_SHARE = 0.6, 0.15, 0.15


@dataclass
class Case:
    """One person: their certificate, their statement, and the answer key."""

    employer: Employer
    certificate: CertificateFigures
    records: list[CandidateRecord] = field(default_factory=list)
    answers: dict[str, set[UUID]] = field(default_factory=dict)
    styles: dict[str, str] = field(default_factory=dict)


class _Statement:
    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.import_id = uuid4()
        self.records: list[CandidateRecord] = []

    def add(
        self,
        on: date,
        amount: Decimal,
        description: str,
        counterparty: str | None = None,
        reference: str | None = None,
    ) -> CandidateRecord:
        record = CandidateRecord(
            record_id=uuid4(),
            import_id=self.import_id,
            row_number=len(self.records) + 2,
            record_date=on,
            amount=amount,
            description=description,
            counterparty=counterparty,
            reference=reference or f"REF{self.rng.randrange(10**8):08d}",
        )
        self.records.append(record)
        return record


def build_cases(count: int, seed: int = SEED) -> list[Case]:
    """``count`` people, cycling through the employers, all from one seed."""
    rng = random.Random(seed)  # noqa: S311 - reproducible synthetic data, not crypto
    return [_case(rng, EMPLOYERS[index % len(EMPLOYERS)]) for index in range(count)]


def large_statement(records: int, seed: int = SEED) -> Case:
    """One person whose statement has ``records`` rows: the UC-08 performance case."""
    rng = random.Random(seed)  # noqa: S311 - reproducible synthetic data, not crypto
    case = _case(rng, EMPLOYERS[0])
    statement = _Statement(rng)
    statement.records = list(case.records)
    start = date(TAX_YEAR - 1, 7, 1)
    while len(statement.records) < records:
        on = start + timedelta(days=rng.randrange(365))
        _noise(rng, statement, on)
    case.records = statement.records[:records]
    return case


def _case(rng: random.Random, employer: Employer) -> Case:
    net = Decimal(rng.randrange(80_000, 600_000))
    values = {"employer_name": employer.legal_name}
    for period in tax_year_periods(TAX_YEAR):
        values[monthly_field(period, NET)] = f"{net}.00"
    document_id = uuid4()
    case = Case(employer, certificate_figures(document_id, TAX_YEAR, values))
    statement = _Statement(rng)
    for period in tax_year_periods(TAX_YEAR):
        year, month = (int(part) for part in period.split("-"))
        for _ in range(rng.randrange(10, 20)):
            _noise(rng, statement, date(year, month, rng.randrange(1, 29)))
        if rng.random() < HARD_NEGATIVE_RATE:
            statement.add(
                date(year, month, rng.randrange(24, 29)), net, f"IBFT FROM {_person(rng)}"
            )
        if rng.random() >= MISSING_MONTH_RATE:
            _salary(rng, case, statement, period=period, net=net)
    case.records = statement.records
    return case


def _salary(
    rng: random.Random, case: Case, statement: _Statement, *, period: str, net: Decimal
) -> None:
    year, month = (int(part) for part in period.split("-"))
    paid_on = date(year, month, rng.randrange(25, 29)) + timedelta(days=rng.randrange(0, 6))
    amount = net
    if rng.random() < WRONG_AMOUNT_RATE:
        amount = net - Decimal(rng.choice((500, 2_000, 10_000, int(net * Decimal("0.2")))))
    style = _style(rng)
    description, counterparty = _narration(rng, case.employer, style, period)
    record = statement.add(paid_on, amount, description, counterparty)
    ref = entry_ref(case.certificate.document_id, period)
    case.answers[ref] = {record.record_id}
    case.styles[ref] = style
    if rng.random() < DUPLICATE_RATE:
        copy = statement.add(paid_on, amount, description, counterparty, record.reference)
        case.answers[ref].add(copy.record_id)


def _style(rng: random.Random) -> str:
    styles = [style for style, _ in NARRATION_STYLES]
    weights = [weight for _, weight in NARRATION_STYLES]
    chosen: str = rng.choices(styles, weights=weights)[0]
    return chosen


def _narration(
    rng: random.Random, employer: Employer, style: str, period: str
) -> tuple[str, str | None]:
    """The narration and counterparty a statement shows for the salary, in ``style``."""
    if style == "misread":
        name = list(employer.statement_name)
        position = rng.randrange(len(name))
        name[position] = "X" if name[position] != "X" else "Y"
        return f"SALARY CREDIT {''.join(name)}", None
    narrations = {
        "exact": (f"SALARY {employer.legal_name.upper()}", employer.legal_name.upper()),
        "legal_form": (
            f"SALARY CREDIT {employer.statement_name} {period}",
            employer.statement_name,
        ),
        "abbreviation": (f"SAL CR {employer.abbreviation} {period}", None),
        "urdu": (f"تنخواہ {employer.urdu}", None),
        "roman_urdu": (f"tankhwah {employer.roman_urdu} {period}", None),
    }
    return narrations.get(style, (f"PAYROLL CREDIT {period}", None))


def _noise(rng: random.Random, statement: _Statement, on: date) -> None:
    roll = rng.random()
    if roll < PURCHASE_SHARE:
        merchant = rng.choice(MERCHANTS)
        statement.add(on, -Decimal(rng.randrange(500, 40_000)), f"POS PURCHASE {merchant}")
    elif roll < PURCHASE_SHARE + CASH_SHARE:
        statement.add(on, -Decimal(rng.choice((5_000, 10_000, 25_000))), "ATM CASH WITHDRAWAL")
    elif roll < PURCHASE_SHARE + CASH_SHARE + TRANSFER_SHARE:
        statement.add(
            on, Decimal(rng.randrange(1_000, 90_000)), f"FUNDS TRANSFER FROM {_person(rng)}"
        )
    else:
        statement.add(on, Decimal(rng.randrange(100, 9_000)), f"REFUND {rng.choice(MERCHANTS)}")


def _person(rng: random.Random) -> str:
    return rng.choice(PEOPLE)
