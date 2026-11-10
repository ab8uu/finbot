"""UC-11 E3.3: a version failing its own cases is logged, audited and reported to the admin."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from finbot.domain.enums import AuditAction
from finbot.domain.exceptions import ServiceUnavailableError
from finbot.interfaces.email_outbox import EmailKind, OutboundEmail
from finbot.orchestration.rule_self_check import report_blocked_rules
from finbot.services.reasoning.rule_registry import RULES, RuleRegistry
from finbot.services.reasoning.rules import salary_tax_ty2026_v1
from finbot.services.reasoning.rules.base import WorkedCase
from tests.fakes.collaborators import FakeClock, RecordingOutbox
from tests.fakes.in_memory_unit_of_work import InMemoryStore, InMemoryUnitOfWork

NOW = datetime(2026, 10, 20, 9, 0, tzinfo=UTC)
BROKEN = replace(
    salary_tax_ty2026_v1.RULE,
    cases=(WorkedCase(Decimal(3_600_000), Decimal(1), "deliberately wrong"),),
)


class UnreachableOutbox:
    async def enqueue(self, message: OutboundEmail) -> None:
        raise ServiceUnavailableError("simulated")


async def _report(
    rules: RuleRegistry, outbox: object, admin: str | None = "admin@example.test"
) -> tuple[int, InMemoryStore]:
    store = InMemoryStore()
    count = await report_blocked_rules(
        rules,
        unit_of_work=lambda: InMemoryUnitOfWork(store),
        outbox=outbox,  # type: ignore[arg-type]
        clock=FakeClock(NOW),
        admin_email=admin,
    )
    return count, store


async def test_healthy_rules_report_nothing() -> None:
    outbox = RecordingOutbox()

    count, store = await _report(RuleRegistry(), outbox)

    assert (count, store.state.audit, outbox.messages) == (0, [], [])


async def test_a_blocked_version_is_audited_and_the_admin_emailed_with_the_failing_case() -> None:
    outbox = RecordingOutbox()

    count, store = await _report(RuleRegistry([BROKEN, RULES[1]]), outbox)

    assert count == 1
    (entry,) = store.state.audit
    assert entry.action is AuditAction.RULE_VERSION_BLOCKED
    assert entry.details == {
        "rule_id": "salary_tax",
        "version": "ty2026_v1",
        "tax_year": 2026,
        "case_taxable_income": "3600000",
        "expected": "1",
        "got": "466000.00",
    }
    (message,) = outbox.messages
    assert (message.kind, message.recipient) == (
        EmailKind.RULE_VERSION_BLOCKED,
        "admin@example.test",
    )
    assert message.details is not None
    assert "ty2026_v1" in message.details
    assert "got 466000.00" in message.details


@pytest.mark.parametrize("admin", [None, ""])
async def test_without_an_admin_address_it_is_still_audited(admin: str | None) -> None:
    outbox = RecordingOutbox()

    count, store = await _report(RuleRegistry([BROKEN]), outbox, admin)

    assert (count, len(store.state.audit), outbox.messages) == (1, 1, [])


async def test_an_unreachable_mail_queue_does_not_stop_the_worker() -> None:
    count, store = await _report(RuleRegistry([BROKEN]), UnreachableOutbox())

    assert (count, len(store.state.audit)) == (1, 1)
