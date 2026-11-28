"""Plain-text bodies for every transactional email.

Plain text rather than HTML: these messages carry security links, and plain
text renders identically in every client and cannot hide a link's real target.
Wording never states whether some *other* address has an account.
"""

from __future__ import annotations

from dataclasses import dataclass

from finbot.interfaces.email_outbox import EmailKind, OutboundEmail

_FOOTER = (
    "\n\n--\nFinBot - tax compliance assistance for Pakistan.\n"
    "This is an automated message; replies are not monitored."
)


@dataclass(frozen=True, slots=True)
class RenderedEmail:
    """Subject and body ready to send."""

    subject: str
    body: str


def render_email(message: OutboundEmail) -> RenderedEmail:
    """Build the subject and body for one queued message."""
    greeting = f"Hello {message.recipient_name},\n\n"
    link = message.link or ""
    subject, text = _CONTENT[message.kind]
    body = text.format(link=link, details=message.details or "")
    return RenderedEmail(subject=subject, body=greeting + body + _FOOTER)


_CONTENT: dict[EmailKind, tuple[str, str]] = {
    EmailKind.VERIFY_EMAIL: (
        "Confirm your FinBot email address",
        "Please confirm this email address to finish setting up your FinBot account:\n\n"
        "{link}\n\n"
        "The link works once and expires after a limited time. If you did not create "
        "a FinBot account, you can ignore this email.",
    ),
    EmailKind.EXISTING_ACCOUNT_NOTICE: (
        "Your FinBot account",
        "Someone tried to create a FinBot account with this email address, but this "
        "address already has an account.\n\n"
        "If that was you and you have forgotten your password, you can set a new one "
        "here:\n\n{link}\n\n"
        "If it was not you, no action is needed - your account has not been changed.",
    ),
    EmailKind.PASSWORD_RESET: (
        "Reset your FinBot password",
        "We received a request to reset your FinBot password. Use this link to choose "
        "a new one:\n\n{link}\n\n"
        "The link works once and expires after a limited time. If you did not ask for "
        "this, you can ignore this email - your password has not been changed.",
    ),
    EmailKind.PASSWORD_CHANGED: (
        "Your FinBot password was changed",
        "The password for your FinBot account was just changed, and every other "
        "signed-in session was signed out.\n\n"
        "If you did not do this, reset your password immediately using "
        '"Forgot password" on the sign-in page.',
    ),
    EmailKind.EMAIL_CHANGED_NOTICE: (
        "Your FinBot email address was changed",
        "The email address on your FinBot account was just changed, so future "
        "messages will go to the new address.\n\n"
        "If you did not make this change, contact your FinBot administrator at once.",
    ),
    EmailKind.ACCOUNT_CLOSED: (
        "Your FinBot account was deleted",
        "Your FinBot account was just deleted at your request. Your documents, "
        "transaction records, questions, calculations and chats have been removed, "
        "and every signed-in session was ended.\n\n"
        "If you did not do this, contact your FinBot administrator at once.",
    ),
    EmailKind.RULE_VERSION_BLOCKED: (
        "FinBot blocked a tax rule version",
        "A tax rule version failed its own worked cases when the worker started, so it has "
        "been blocked: no calculation will use it, and calculations that need it are "
        "declined until it is fixed.\n\n{details}",
    ),
}
