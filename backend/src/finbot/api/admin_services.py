from __future__ import annotations

from dataclasses import dataclass

from finbot.application.admin_service import AdminService


@dataclass(frozen=True, slots=True)
class AdminServices:
    admin: AdminService
