"""UC-03 A1.3 consent grant, A2.3 withdrawal, E2.3 unconfirmed withdrawal."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

import pytest

from finbot.application.consent_service import ConsentService, WithdrawalConsequence
from finbot.domain.enums import AuditAction
from finbot.domain.exceptions import ConfirmationRequiredError
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork
from tests.fakes.in_memory_unit_of_work import InMemoryUnitOfWork
from tests.unit.application.conftest import Harness


class RecordingParticipant:
    """Stands in for the M2/M3/M5 data owners."""

    def __init__(self, subject: str, affected: int) -> None:
        self._subject = subject
        self._affected = affected
        self.withdrawn_for: list[UUID] = []

    @property
    def subject(self) -> str:
        return self._subject

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        return self._affected

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
        self.withdrawn_for.append(user_id)
        return self._affected


def _service_with(harness: Harness, *participants: RecordingParticipant) -> ConsentService:
    return ConsentService(
        unit_of_work=lambda: InMemoryUnitOfWork(harness.store),
        clock=harness.clock,
        participants=participants,
    )


async def test_grant_records_consent_time(harness: Harness) -> None:
    user = await harness.register_verified()

    granted = await harness.consent.grant(user.user_id)

    assert granted.consent_granted_at == harness.clock.now()


async def test_grant_is_audited(harness: Harness) -> None:
    user = await harness.register_verified()

    await harness.consent.grant(user.user_id)

    assert harness.store.audit_actions()[-1] == AuditAction.CONSENT_GRANTED.value


async def test_granting_twice_keeps_the_original_time(harness: Harness) -> None:
    user = await harness.register_verified()
    first = await harness.consent.grant(user.user_id)

    second = await harness.consent.grant(user.user_id)

    assert second.consent_granted_at == first.consent_granted_at


async def test_describe_withdrawal_lists_every_consequence(harness: Harness) -> None:
    user = await harness.register_verified()

    impact = await harness.consent.describe_withdrawal(user.user_id)

    assert set(impact.consequences) == set(WithdrawalConsequence)


async def test_describe_withdrawal_counts_records_per_participant(harness: Harness) -> None:
    user = await harness.register_verified()
    service = _service_with(harness, RecordingParticipant("documents", 3))

    impact = await service.describe_withdrawal(user.user_id)

    assert impact.affected_records == {"documents": 3}


async def test_describe_withdrawal_changes_nothing(harness: Harness) -> None:
    user = await harness.register_verified()
    commits = harness.store.commits

    await harness.consent.describe_withdrawal(user.user_id)

    assert harness.store.commits == commits


async def test_unconfirmed_withdrawal_is_refused(harness: Harness) -> None:
    user = await harness.register_verified()
    await harness.consent.grant(user.user_id)

    with pytest.raises(ConfirmationRequiredError):
        await harness.consent.withdraw(user.user_id, consequences_confirmed=False)


async def test_unconfirmed_withdrawal_keeps_consent(harness: Harness) -> None:
    user = await harness.register_verified()
    await harness.consent.grant(user.user_id)

    with pytest.raises(ConfirmationRequiredError):
        await harness.consent.withdraw(user.user_id, consequences_confirmed=False)

    assert harness.user_by_email(user.email).has_consent


async def test_confirmed_withdrawal_clears_consent(harness: Harness) -> None:
    user = await harness.register_verified()
    await harness.consent.grant(user.user_id)

    withdrawn = await harness.consent.withdraw(user.user_id, consequences_confirmed=True)

    assert withdrawn.has_consent is False


async def test_withdrawal_runs_every_participant(harness: Harness) -> None:
    user = await harness.register_verified()
    documents = RecordingParticipant("documents", 2)
    transactions = RecordingParticipant("transaction_records", 5)
    service = _service_with(harness, documents, transactions)
    await service.grant(user.user_id)

    await service.withdraw(user.user_id, consequences_confirmed=True)

    assert (documents.withdrawn_for, transactions.withdrawn_for) == ([user.user_id], [user.user_id])


async def test_withdrawal_audits_counts_per_participant(harness: Harness) -> None:
    user = await harness.register_verified()
    service = _service_with(harness, RecordingParticipant("documents", 2))
    await service.grant(user.user_id)

    await service.withdraw(user.user_id, consequences_confirmed=True)

    entry = harness.store.state.audit[-1]
    assert (entry.action, entry.details) == (AuditAction.CONSENT_WITHDRAWN, {"documents": 2})


async def test_withdrawal_without_consent_is_a_no_op(harness: Harness) -> None:
    user = await harness.register_verified()
    commits = harness.store.commits

    await harness.consent.withdraw(user.user_id, consequences_confirmed=True)

    assert harness.store.commits == commits


async def test_regranting_after_withdrawal_records_a_new_time(harness: Harness) -> None:
    user = await harness.register_verified()
    first = await harness.consent.grant(user.user_id)
    await harness.consent.withdraw(user.user_id, consequences_confirmed=True)
    harness.clock.advance(timedelta(hours=1))

    regranted = await harness.consent.grant(user.user_id)

    assert regranted.consent_granted_at != first.consent_granted_at
