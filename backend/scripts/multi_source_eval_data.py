"""A seeded, synthetic multi-source reconciliation set with known answers (FR-REC-01).

Each case is one person with three kinds of confirmed document - a salary
certificate, one or two withholding tax certificates and a few invoices -
and two record sources: the bank's export, and a second import of the same
account (a scanned statement) that repeats about a third of the bank's rows.

Against those documents the records plant every discrepancy FR-REC-03 names
for a document: a payment that never arrives (MISSING), one of the wrong
amount (INCONSISTENT_AMOUNT), a withholding payment of the full gross or an
invoice paid without its sales tax (TAX_FIELD_MISMATCH), and a payment
recorded twice in one source (DUPLICATE). Around them sit card purchases,
cash, transfers and credits of the same amount from someone else. Parties
are named the way statements name them: exactly, with the legal form
written differently, abbreviated, misread, in Urdu or in Roman Urdu.

The salary part comes from ``reconciliation_eval_data``. Every party, person
and amount is invented (SRS NFR-PRI-04).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from finbot.domain.enums import DocumentType, FindingType
from finbot.services.reconciliation.certificate_figures import CertificateFigures
from finbot.services.reconciliation.document_figures import DocumentFigures, document_figures
from finbot.services.reconciliation.matching import CandidateRecord
from scripts.reconciliation_eval_data import EMPLOYERS, TAX_YEAR, Employer, _case, _style

DEV_SEED = 20261111
TEST_SEED = 20261112  # held out: never looked at while the matching was built
SCAN_OVERLAP = 0.35
MISSING_RATE = 0.10
WRONG_AMOUNT_RATE = 0.08
TAX_NOT_TAKEN_RATE = 0.10
DUPLICATE_RATE = 0.05
HARD_NEGATIVE_RATE = 0.10
WITHHOLDING_RATE = Decimal("0.06")
SALES_TAX_RATE = Decimal("0.18")

AGENTS = (
    Employer(
        "Indus Freight Services (Private) Limited", "INDUS FREIGHT SERVICES PVT LTD", "IFS",
        "انڈس فریٹ سروسز", "indus freight services",
    ),
    Employer(
        "Barani Consultancy Limited", "BARANI CONSULTANCY LTD", "BCL",
        "بارانی کنسلٹنسی", "barani consultancy",
    ),
    Employer(
        "Shahdara Builders (Pvt.) Ltd.", "SHAHDARA BUILDERS PRIVATE LIMITED", "SBL",
        "شاہدرہ بلڈرز", "shahdara builders",
    ),
    Employer(
        "Kalam Publishing House Limited", "KALAM PUBLISHING HOUSE LTD", "KPH",
        "قلم پبلشنگ ہاؤس", "kalam publishing",
    ),
)  # fmt: skip
SELLERS = (
    Employer(
        "Ravi Office Supplies", "RAVI OFFICE SUPPLIES", "ROS", "راوی آفس سپلائز", "ravi office"
    ),
    Employer(
        "Saqib Electronics (Private) Limited", "SAQIB ELECTRONICS PVT LTD", "SEL",
        "ثاقب الیکٹرانکس", "saqib electronics",
    ),
    Employer(
        "Noor Printing Press", "NOOR PRINTING PRESS", "NPP", "نور پرنٹنگ پریس", "noor printing"
    ),
    Employer(
        "Tariq Hardware & Sanitary Store", "TARIQ HARDWARE AND SANITARY", "THS",
        "طارق ہارڈویئر", "tariq hardware",
    ),
    Employer(
        "Bismillah Traders", "BISMILLAH TRADERS", "BT", "بسم اللہ ٹریڈرز", "bismillah traders"
    ),
)  # fmt: skip
PEOPLE = ("AHMED RAZA", "SANA IQBAL", "BILAL AKHTAR", "HINA SHAH")


@dataclass
class MultiSourceCase:
    """One person: their documents, two record sources, and the answer key."""

    documents: list[CertificateFigures | DocumentFigures]
    records: list[CandidateRecord]
    # entry ref -> the record ids that are its payment (a duplicate's copy counts)
    answers: dict[str, set[UUID]] = field(default_factory=dict)
    # entry ref -> how the statement named the party
    styles: dict[str, str] = field(default_factory=dict)
    # (finding type, entry ref) the engine should report
    planted: set[tuple[FindingType, str]] = field(default_factory=set)
    # records that are the scanned statement's copy of a bank row (not duplicates)
    scan_copies: set[UUID] = field(default_factory=set)


class _Source:
    def __init__(self) -> None:
        self.import_id = uuid4()
        self.records: list[CandidateRecord] = []

    def add(
        self, on: date, amount: Decimal, description: str, counterparty: str | None = None
    ) -> CandidateRecord:
        record = CandidateRecord(
            uuid4(), self.import_id, len(self.records) + 2, on, amount, description, counterparty
        )
        self.records.append(record)
        return record


def build_cases(count: int, seed: int) -> list[MultiSourceCase]:
    """``count`` people, all from one seed."""
    rng = random.Random(seed)  # noqa: S311 - reproducible synthetic data, not crypto
    return [_person(rng, index) for index in range(count)]


def _person(rng: random.Random, index: int) -> MultiSourceCase:
    salary = _case(rng, EMPLOYERS[index % len(EMPLOYERS)])
    bank = _Source()
    bank.import_id = salary.records[0].import_id if salary.records else bank.import_id
    bank.records = list(salary.records)
    case = MultiSourceCase([salary.certificate], [], dict(salary.answers), dict(salary.styles))
    for ref, answer in salary.answers.items():
        if len(answer) > 1:
            case.planted.add((FindingType.DUPLICATE, ref))
    by_id = {record.record_id: record for record in salary.records}
    for entry in salary.certificate.entries():
        if entry.ref not in salary.answers:
            case.planted.add((FindingType.MISSING, entry.ref))
        elif by_id[next(iter(salary.answers[entry.ref]))].amount != entry.expected_amount:
            case.planted.add((FindingType.INCONSISTENT_AMOUNT, entry.ref))
    for _ in range(rng.randint(1, 2)):
        _withholding(rng, case, bank)
    for _ in range(rng.randint(2, 4)):
        _invoice(rng, case, bank)
    scan = _Source()
    paying = {record_id: ref for ref, ids in case.answers.items() for record_id in ids}
    for record in bank.records:
        if rng.random() < SCAN_OVERLAP:
            # OCR reads the narration in another case; date and amount agree.
            copy = scan.add(record.record_date, record.amount, record.description.title())
            case.scan_copies.add(copy.record_id)
            if record.record_id in paying:  # the scanned copy is the same payment
                case.answers[paying[record.record_id]].add(copy.record_id)
    case.records = bank.records + scan.records
    return case


def _withholding(rng: random.Random, case: MultiSourceCase, bank: _Source) -> None:
    agent = rng.choice(AGENTS)
    gross = Decimal(rng.randrange(50_000, 900_000))
    tax = (gross * WITHHOLDING_RATE).quantize(Decimal(1))
    paid_on = date(TAX_YEAR - 1, 7, 1) + timedelta(days=rng.randrange(20, 340))
    figures = document_figures(
        DocumentType.WITHHOLDING_CERTIFICATE,
        uuid4(),
        TAX_YEAR,
        {
            "withholding_agent_name": agent.legal_name,
            "tax_year": str(TAX_YEAR),
            "payment_date": paid_on.isoformat(),
            "gross_amount": f"{gross}.00",
            "tax_deducted": f"{tax}.00",
        },
    )
    case.documents.append(figures)
    (entry,) = figures.entries()
    if rng.random() < HARD_NEGATIVE_RATE:
        bank.add(paid_on + timedelta(days=1), gross - tax, f"IBFT FROM {rng.choice(PEOPLE)}")
    roll = rng.random()
    if roll < MISSING_RATE:
        case.planted.add((FindingType.MISSING, entry.ref))
        return
    amount = gross - tax
    if roll < MISSING_RATE + TAX_NOT_TAKEN_RATE:
        amount = gross
        case.planted.add((FindingType.TAX_FIELD_MISMATCH, entry.ref))
    elif roll < MISSING_RATE + TAX_NOT_TAKEN_RATE + WRONG_AMOUNT_RATE:
        amount -= Decimal(rng.choice((1_000, 5_000)))
        case.planted.add((FindingType.INCONSISTENT_AMOUNT, entry.ref))
    _pay(
        rng, case, bank, ref=entry.ref, party=agent,
        on=paid_on + timedelta(days=rng.randrange(0, 4)), amount=amount,
    )  # fmt: skip


def _invoice(rng: random.Random, case: MultiSourceCase, bank: _Source) -> None:
    seller = rng.choice(SELLERS)
    excluding = Decimal(rng.randrange(2_000, 300_000))
    sales_tax = (excluding * SALES_TAX_RATE).quantize(Decimal(1))
    issued = date(TAX_YEAR - 1, 7, 1) + timedelta(days=rng.randrange(0, 300))
    figures = document_figures(
        DocumentType.INVOICE,
        uuid4(),
        TAX_YEAR,
        {
            "seller_name": seller.legal_name,
            "invoice_number": f"{seller.abbreviation}-{rng.randrange(10_000):04d}",
            "invoice_date": issued.isoformat(),
            "total_excl_tax": f"{excluding}.00",
            "total_sales_tax": f"{sales_tax}.00",
            "total_amount": f"{excluding + sales_tax}.00",
        },
    )
    case.documents.append(figures)
    (entry,) = figures.entries()
    roll = rng.random()
    if roll < MISSING_RATE:
        case.planted.add((FindingType.MISSING, entry.ref))
        return
    amount = excluding + sales_tax
    if roll < MISSING_RATE + TAX_NOT_TAKEN_RATE:
        amount = excluding
        case.planted.add((FindingType.TAX_FIELD_MISMATCH, entry.ref))
    elif roll < MISSING_RATE + TAX_NOT_TAKEN_RATE + WRONG_AMOUNT_RATE:
        amount -= Decimal(rng.choice((500, 2_000)))
        case.planted.add((FindingType.INCONSISTENT_AMOUNT, entry.ref))
    paid_on = issued + timedelta(days=rng.randrange(0, 45))
    _pay(rng, case, bank, ref=entry.ref, party=seller, on=paid_on, amount=-amount)


def _pay(
    rng: random.Random,
    case: MultiSourceCase,
    bank: _Source,
    *,
    ref: str,
    party: Employer,
    on: date,
    amount: Decimal,
) -> None:
    style = _style(rng)
    incoming = amount > 0
    narration = _narration(rng, party, style, incoming)
    record = bank.add(on, amount, narration)
    case.answers[ref] = {record.record_id}
    case.styles[ref] = style
    if rng.random() < DUPLICATE_RATE:
        copy = bank.add(on, amount, narration)
        case.answers[ref].add(copy.record_id)
        case.planted.add((FindingType.DUPLICATE, ref))


def _narration(rng: random.Random, party: Employer, style: str, incoming: bool) -> str:
    verb = "IBFT FROM" if incoming else "IBFT TO"
    if style == "misread":
        name = list(party.statement_name)
        position = rng.randrange(len(name))
        name[position] = "X" if name[position] != "X" else "Y"
        return f"{verb} {''.join(name)}"
    return {
        "exact": f"{verb} {party.legal_name.upper()}",
        "legal_form": f"{verb} {party.statement_name}",
        "abbreviation": f"{verb} {party.abbreviation}",
        "urdu": f"ادائیگی {party.urdu}",
        "roman_urdu": f"adaigi {party.roman_urdu}",
    }.get(style, "IBFT PAYMENT" if incoming else "FUNDS TRANSFER")
