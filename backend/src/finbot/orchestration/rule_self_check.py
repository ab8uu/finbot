"""UC-11 E3.3: report every rule version blocked by its own worked cases, at worker start.

The registry has already run every version's cases and kept the failing ones
out of selection; this makes the failure visible. Each blocked version gets
one ERROR-level log entry, one audit entry naming the rule, the version and
the failing case, and one email to the platform administrator configured for
the deployment. A deployment with no administrator address still logs and
audits, and says that nobody could be emailed.
"""

from __future__ import annotations

import structlog

from finbot.domain.enums import AuditAction
from finbot.domain.exceptions import ServiceUnavailableError
from finbot.domain.models.audit import AuditEntry
from finbot.interfaces.clock import IClock
from finbot.interfaces.email_outbox import EmailKind, IEmailOutbox, OutboundEmail
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.services.reasoning.rule_registry import BlockedRule, RuleRegistry

ADMIN_NAME = "FinBot administrator"

_logger = structlog.get_logger(__name__)


def alert_text(blocked: BlockedRule) -> str:
    """What the administrator is told: the rule, the version and the case it fails."""
    rule, case = blocked.rule, blocked.case
    return (
        f"Rule: {rule.rule_id}\n"
        f"Version: {rule.version} (tax year {rule.tax_year})\n"
        f"Failing case: taxable income Rs. {case.taxable_income}, "
        f"expected Rs. {case.expected_tax}, got {blocked.got}\n"
        f"Working of the case: {case.working}"
    )


async def report_blocked_rules(
    registry: RuleRegistry,
    *,
    unit_of_work: UnitOfWorkFactory,
    outbox: IEmailOutbox,
    clock: IClock,
    admin_email: str | None,
) -> int:
    """Log, audit and email each blocked version; returns how many were blocked."""
    blocked = registry.blocked
    if not blocked:
        return 0
    now = clock.now()
    async with unit_of_work() as unit:
        for item in blocked:
            _logger.error(
                "rule_version_blocked",
                rule_id=item.rule.rule_id,
                version=item.rule.version,
                case_taxable_income=str(item.case.taxable_income),
                expected=str(item.case.expected_tax),
                got=str(item.got),
            )
            await unit.audit.record(
                AuditEntry(
                    AuditAction.RULE_VERSION_BLOCKED,
                    now,
                    None,
                    {
                        "rule_id": item.rule.rule_id,
                        "version": item.rule.version,
                        "tax_year": item.rule.tax_year,
                        "case_taxable_income": str(item.case.taxable_income),
                        "expected": str(item.case.expected_tax),
                        "got": str(item.got),
                    },
                )
            )
        await unit.commit()
    if not admin_email:
        _logger.error("rule_version_blocked_admin_not_configured", blocked=len(blocked))
        return len(blocked)
    for item in blocked:
        try:
            await outbox.enqueue(
                OutboundEmail(
                    kind=EmailKind.RULE_VERSION_BLOCKED,
                    recipient=admin_email,
                    recipient_name=ADMIN_NAME,
                    details=alert_text(item),
                )
            )
        except ServiceUnavailableError:
            _logger.error(  # noqa: TRY400 - nothing in the traceback helps an operator
                "rule_version_blocked_email_not_queued",
                rule_id=item.rule.rule_id,
                version=item.rule.version,
            )
    return len(blocked)
