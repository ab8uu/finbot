"""The admin dashboard's API: Platform Admins only.

Every operation requires a signed-in PLATFORM_ADMIN; anyone else gets 403.
Reads are platform-wide; the few controls act on accounts, never on a user's
documents, records or questions, and each is audited with the admin as actor.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query

from finbot.api.dependencies import Admin, CurrentUser
from finbot.api.errors import problem_responses
from finbot.api.schemas.admin import (
    AdminUserResponse,
    AuditEntryResponse,
    EscalationResponse,
    InsightResponse,
    OverviewResponse,
    RoleRequest,
    SignOutResponse,
    UserPageResponse,
    UserStateResponse,
)
from finbot.domain.enums import UserRole
from finbot.interfaces.admin_queries import AccountState, InsightArea, UserFilter, UserSort

router = APIRouter(prefix="/admin", tags=["admin"])

_UNAUTHORIZED = HTTPStatus.UNAUTHORIZED
_FORBIDDEN = HTTPStatus.FORBIDDEN
_NOT_FOUND = HTTPStatus.NOT_FOUND
_INVALID = HTTPStatus.UNPROCESSABLE_ENTITY
_MALFORMED = HTTPStatus.BAD_REQUEST
_UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE
_READ = problem_responses(_UNAUTHORIZED, _FORBIDDEN, _UNAVAILABLE)
_ACT = problem_responses(_UNAUTHORIZED, _FORBIDDEN, _NOT_FOUND, _INVALID, _UNAVAILABLE)
_ACT_WITH_BODY = problem_responses(
    _MALFORMED, _UNAUTHORIZED, _FORBIDDEN, _NOT_FOUND, _INVALID, _UNAVAILABLE
)

UserId = Annotated[UUID, Path(description="The account's id")]


@router.get("/overview", responses=_READ)
async def overview(user: CurrentUser, services: Admin) -> OverviewResponse:
    """Counts, the last 30 days, the law library, the tax rules and the model's spend."""
    return OverviewResponse.of(await services.admin.overview(user))


@router.get("/insights/{area}", responses=_READ)
async def insight(
    area: Annotated[InsightArea, Path(description="Which overview tile")],
    user: CurrentUser,
    services: Admin,
) -> InsightResponse:
    """The detailed page behind one of the overview's four tiles."""
    return InsightResponse.of(area, await services.admin.insight(user, area))


@router.get("/users", responses=_READ)
async def users(
    *,
    user: CurrentUser,
    services: Admin,
    search: Annotated[str, Query(max_length=200)] = "",
    role: Annotated[UserRole | None, Query(description="Only accounts with this role")] = None,
    state: Annotated[AccountState | None, Query(description="Only accounts in this state")] = None,
    sort: Annotated[UserSort, Query(description="How the list is ordered")] = UserSort.NEWEST,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> UserPageResponse:
    """Accounts matching ``search`` in the name or email, a role and a state."""
    query = UserFilter(search=search, role=role, state=state, sort=sort)
    page = await services.admin.users(user, query, limit=limit, offset=offset)
    return UserPageResponse(
        users=[AdminUserResponse.of(row) for row in page.rows], total=page.total
    )


@router.post("/users/{user_id}/suspend", responses=_ACT)
async def suspend(user_id: UserId, user: CurrentUser, services: Admin) -> UserStateResponse:
    """Suspend an account and end its sessions."""
    return UserStateResponse.of(await services.admin.suspend(user, user_id))


@router.post("/users/{user_id}/reinstate", responses=_ACT)
async def reinstate(user_id: UserId, user: CurrentUser, services: Admin) -> UserStateResponse:
    """Lift a suspension."""
    return UserStateResponse.of(await services.admin.reinstate(user, user_id))


@router.post("/users/{user_id}/unlock", responses=_ACT)
async def unlock(user_id: UserId, user: CurrentUser, services: Admin) -> UserStateResponse:
    """Lift a lockout from failed sign-ins early."""
    return UserStateResponse.of(await services.admin.unlock(user, user_id))


@router.post("/users/{user_id}/sign-out", responses=_ACT)
async def sign_out(user_id: UserId, user: CurrentUser, services: Admin) -> SignOutResponse:
    """End every session of an account."""
    return SignOutResponse(sessions_ended=await services.admin.sign_out(user, user_id))


@router.put("/users/{user_id}/role", responses=_ACT_WITH_BODY)
async def set_role(
    user_id: UserId, body: RoleRequest, user: CurrentUser, services: Admin
) -> UserStateResponse:
    """Change what an account may do."""
    return UserStateResponse.of(await services.admin.set_role(user, user_id, body.role))


@router.get("/audit", responses=_READ)
async def audit(
    user: CurrentUser,
    services: Admin,
    action: Annotated[str, Query(max_length=64, description="An action or its prefix")] = "",
    actor_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[AuditEntryResponse]:
    """The newest audit entries."""
    rows = await services.admin.audit(user, action_prefix=action, actor_id=actor_id, limit=limit)
    return [AuditEntryResponse.of(row) for row in rows]


@router.get("/escalations", responses=_READ)
async def escalations(
    user: CurrentUser, services: Admin, limit: Annotated[int, Query(ge=1, le=100)] = 50
) -> list[EscalationResponse]:
    """Questions FinBot could not answer and findings users escalated."""
    rows = await services.admin.escalations(user, limit=limit)
    return [EscalationResponse.of(row) for row in rows]
