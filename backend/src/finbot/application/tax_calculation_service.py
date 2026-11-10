"""UC-11 steps 1, 4-6 and 10, A1.5, A2.10, E2.6: offering, requesting and reading calculations.

The user picks a calculation and a tax year; the inputs it needs are listed,
pre-filled from a confirmed salary certificate of that year where one exists
(A1.5), and checked here so a bad value is refused next to its field (E2.6).
The rule itself runs in the worker (the calculation graph). Changing an input
requests a new calculation, so every earlier result stays as it was (A2.10).
A tax year with no tested rule is still accepted: the worker declines it with
a case summary (E1.3), which is recorded like any other outcome.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4

import structlog

from finbot.application.tax_question_service import checked_tax_year
from finbot.domain.enums import (
    AuditAction,
    DocumentStatus,
    DocumentType,
    JobStatus,
    JobType,
    RunStatus,
)
from finbot.domain.exceptions import (
    FieldValidationError,
    ServiceUnavailableError,
    TaxCalculationNotFoundError,
)
from finbot.domain.field_values import parse_money
from finbot.domain.models.audit import calculation_event
from finbot.domain.models.extracted_field import PlainValue
from finbot.domain.models.job import Job
from finbot.domain.models.knowledge_base import EvidenceRecord
from finbot.domain.models.tax import TaxCalculation
from finbot.interfaces.clock import IClock
from finbot.interfaces.job_queue import IJobQueue
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.services.reasoning.calculation_types import (
    CALCULATION_TYPES,
    CalculationType,
    checked_salary_inputs,
    stored_inputs,
)
from finbot.services.reasoning.rule_registry import RuleRegistry
from finbot.services.reasoning.rules.base import RuleInputError

_logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Prefill:
    """Values read from one confirmed certificate, for the user to confirm (A1.5)."""

    document_id: UUID
    values: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class CalculationOffer:
    """A calculation the user can request, the years it covers and any pre-filled inputs."""

    kind: CalculationType
    tax_years: tuple[int, ...]
    prefill: Prefill | None


@dataclass(frozen=True, slots=True)
class SalaryTaxRequest:
    """UC-11 step 5: the inputs the user confirmed."""

    tax_year: int
    taxable_income: Decimal
    salary_exceeds_75_percent: bool
    tax_already_deducted: Decimal | None = None
    rule_id: str = "salary_tax"


@dataclass(frozen=True, slots=True)
class CalculationView:
    """A calculation with the provisions it cites, resolved to citable records, in order."""

    calculation: TaxCalculation
    evidence: tuple[EvidenceRecord, ...]


class TaxCalculationService:
    """Everything is injected; this class reads no configuration."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        job_queue: IJobQueue,
        clock: IClock,
        rules: RuleRegistry,
    ) -> None:
        """Collaborators come from the composition root."""
        self._unit_of_work = unit_of_work
        self._job_queue = job_queue
        self._clock = clock
        self._rules = rules

    async def offers(
        self, user_id: UUID, tax_year: int | None = None
    ) -> Sequence[CalculationOffer]:
        """UC-11 steps 1 and 4, and A1.5 when a tax year is chosen."""
        year = checked_tax_year(tax_year)
        async with self._unit_of_work() as unit:
            prefill = None if year is None else await _prefill(unit, user_id, year)
        return [
            CalculationOffer(
                kind=kind,
                tax_years=self._rules.tax_years(kind.rule_id),
                prefill=None if prefill is None else _for(kind, prefill),
            )
            for kind in CALCULATION_TYPES.values()
        ]

    async def request(self, user_id: UUID, request: SalaryTaxRequest) -> TaxCalculation:
        """UC-11 steps 5-6: check the inputs and queue the calculation."""
        if request.rule_id not in CALCULATION_TYPES:
            raise FieldValidationError("rule_id", ["unknown_calculation"])
        year = request.tax_year
        checked_tax_year(year)
        try:
            inputs = checked_salary_inputs(
                request.taxable_income,
                request.salary_exceeds_75_percent,
                request.tax_already_deducted,
            )
        except RuleInputError as refused:
            raise FieldValidationError(refused.field, [refused.code]) from None
        now = self._clock.now()
        calculation = TaxCalculation(
            calculation_id=uuid4(),
            user_id=user_id,
            rule_id=request.rule_id,
            tax_year=year,
            input_values=stored_inputs(inputs),
            status=RunStatus.QUEUED,
            requested_at=now,
        )
        job = Job(
            uuid4(),
            JobType.TAX_CALCULATION,
            calculation.calculation_id,
            user_id,
            JobStatus.QUEUED,
            now,
        )
        async with self._unit_of_work() as unit:
            await unit.tax.add_calculation(calculation)
            await unit.jobs.add(job)
            await unit.audit.record(
                calculation_event(
                    AuditAction.TAX_CALCULATION_REQUESTED,
                    now,
                    actor_id=user_id,
                    calculation_id=calculation.calculation_id,
                    rule_id=calculation.rule_id,
                    tax_year=year,
                )
            )
            await unit.commit()
        try:
            await self._job_queue.enqueue_tax_calculation(job.job_id)
        except ServiceUnavailableError:
            _logger.warning("tax_calculation_enqueue_deferred", job_id=str(job.job_id))
        return calculation

    async def get(self, user_id: UUID, calculation_id: UUID) -> CalculationView:
        """One calculation, polled until it completes (UC-11 step 10)."""
        async with self._unit_of_work() as unit:
            found = await unit.tax.get_calculation(calculation_id)
            if found is None or found.user_id != user_id:
                raise TaxCalculationNotFoundError("no such calculation for this user")
            records = await unit.knowledge_base.get_evidence(found.citations)
        by_id = {record.evidence_id: record for record in records}
        return CalculationView(found, tuple(by_id[i] for i in found.citations if i in by_id))

    async def recent(self, user_id: UUID) -> Sequence[TaxCalculation]:
        """The user's calculations, newest first."""
        async with self._unit_of_work() as unit:
            return await unit.tax.list_calculations(user_id)


async def _prefill(unit: IUnitOfWork, user_id: UUID, tax_year: int) -> Prefill | None:
    """The newest confirmed salary certificate of that year, as plain field values."""
    for document in await unit.documents.list_for_user(user_id):
        if (
            document.document_type is DocumentType.SALARY_CERTIFICATE
            and document.status is DocumentStatus.EXTRACTED
            and document.tax_year == tax_year
        ):
            values = {
                field.field_name: field.current.text
                for field in await unit.documents.list_fields(document.document_id)
                if isinstance(field.current, PlainValue)
            }
            return Prefill(document.document_id, values)
    return None


def _for(kind: CalculationType, prefill: Prefill) -> Prefill:
    """Only the inputs this calculation takes, as plain amounts under their input names."""
    values: dict[str, str] = {}
    for spec in kind.inputs:
        text = prefill.values.get(spec.certificate_field or "")
        if text is None:
            continue
        try:
            values[spec.name] = str(parse_money(text))
        except InvalidOperation:
            continue
    return Prefill(prefill.document_id, values)
