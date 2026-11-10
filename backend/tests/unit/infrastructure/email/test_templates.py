from __future__ import annotations

import pytest

from finbot.infrastructure.email.templates import render_email
from finbot.interfaces.email_outbox import EmailKind, OutboundEmail

LINK = "http://localhost:5173/verify-email#token=abc123"
KINDS_WITH_LINKS = (
    EmailKind.VERIFY_EMAIL,
    EmailKind.PASSWORD_RESET,
    EmailKind.EXISTING_ACCOUNT_NOTICE,
)


def _message(kind: EmailKind, link: str | None = LINK) -> OutboundEmail:
    return OutboundEmail(
        kind=kind, recipient="areeb@example.com", recipient_name="Areeb", link=link
    )


@pytest.mark.parametrize("kind", list(EmailKind))
def test_every_kind_has_a_subject_and_greets_the_recipient(kind: EmailKind) -> None:
    rendered = render_email(_message(kind))

    assert rendered.subject
    assert rendered.body.startswith("Hello Areeb,")


@pytest.mark.parametrize("kind", KINDS_WITH_LINKS)
def test_link_bearing_kinds_include_the_link(kind: EmailKind) -> None:
    rendered = render_email(_message(kind))

    assert LINK in rendered.body


@pytest.mark.parametrize("kind", [k for k in EmailKind if k not in KINDS_WITH_LINKS])
def test_notices_render_without_a_link(kind: EmailKind) -> None:
    rendered = render_email(_message(kind, link=None))

    assert "{link}" not in rendered.body
    assert "None" not in rendered.body


def test_body_never_contains_the_recipient_address() -> None:
    rendered = render_email(_message(EmailKind.EXISTING_ACCOUNT_NOTICE))

    assert "areeb@example.com" not in rendered.body


def test_braces_in_a_name_are_not_treated_as_placeholders() -> None:
    message = OutboundEmail(
        kind=EmailKind.VERIFY_EMAIL, recipient="a@example.com", recipient_name="{link}", link=LINK
    )

    rendered = render_email(message)

    assert rendered.body.startswith("Hello {link},")


def test_a_blocked_rule_alert_carries_its_details() -> None:
    message = OutboundEmail(
        kind=EmailKind.RULE_VERSION_BLOCKED,
        recipient="admin@example.test",
        recipient_name="FinBot administrator",
        details="Rule salary_tax, version ty2026_v1",
    )

    rendered = render_email(message)

    assert "Rule salary_tax, version ty2026_v1" in rendered.body
    assert "{details}" not in rendered.body
