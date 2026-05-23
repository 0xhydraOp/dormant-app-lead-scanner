"""Email classification helpers."""

from __future__ import annotations

from config import PERSONAL_EMAIL_DOMAINS


def email_domain(email: str) -> str:
    """Return the lower-case domain part of an email address."""
    if not email or "@" not in email:
        return ""
    return email.rsplit("@", 1)[-1].strip().lower()


def is_personal_email(email: str) -> bool:
    """Return whether the email looks like a personal/free mailbox."""
    return email_domain(email) in PERSONAL_EMAIL_DOMAINS
