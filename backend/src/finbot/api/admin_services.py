"""What the admin router needs, built once by the composition root."""

from __future__ import annotations

from dataclasses import dataclass

from finbot.application.admin_service import AdminService


@dataclass(frozen=True, slots=True)
class AdminServices:
    """The admin dashboard's application service."""

    admin: AdminService
