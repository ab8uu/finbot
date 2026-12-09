from __future__ import annotations

from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Response

from finbot.api.dependencies import CurrentUser, Tax, question_rate_limited
from finbot.api.errors import problem_responses
from finbot.api.schemas.tax import (
    CalculationRequest,
    CalculationResponse,
    CalculationSummaryResponse,
    CalculationTypeResponse,
    ConversationItemRequest,
    ConversationItemResponse,
    ConversationRenameRequest,
    ConversationResponse,
    ConversationSummaryResponse,
    QuestionRequest,
    QuestionResponse,
    QuestionSummaryResponse,
    TaxYear,
)

router = APIRouter(tags=["tax"])

_UNAUTHORIZED = HTTPStatus.UNAUTHORIZED
_NOT_FOUND = HTTPStatus.NOT_FOUND
_INVALID = HTTPStatus.UNPROCESSABLE_ENTITY
_MALFORMED = HTTPStatus.BAD_REQUEST
_THROTTLED = HTTPStatus.TOO_MANY_REQUESTS
_UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE

QueryId = Annotated[UUID, Path(description="The question's id")]
ConversationId = Annotated[UUID, Path(description="The conversation's id")]
CalculationId = Annotated[UUID, Path(description="The calculation's id")]


@router.post(
    "/conversations",
    status_code=HTTPStatus.CREATED,
    responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE),
)
async def start_conversation(user: CurrentUser, services: Tax) -> ConversationResponse:
    return ConversationResponse.of(await services.conversations.start(user.user_id))


@router.get("/conversations", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def list_conversations(user: CurrentUser, services: Tax) -> list[ConversationSummaryResponse]:
    return [
        ConversationSummaryResponse.of(summary)
        for summary in await services.conversations.history(user.user_id)
    ]


@router.patch(
    "/conversations/{conversation_id}",
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _NOT_FOUND, _INVALID, _UNAVAILABLE),
)
async def rename_conversation(
    conversation_id: ConversationId,
    body: ConversationRenameRequest,
    user: CurrentUser,
    services: Tax,
) -> ConversationSummaryResponse:
    summary = await services.conversations.rename(user.user_id, conversation_id, body.title)
    return ConversationSummaryResponse.of(summary)


@router.delete(
    "/conversations/{conversation_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
)
async def delete_conversation(
    conversation_id: ConversationId, user: CurrentUser, services: Tax
) -> Response:
    await services.conversations.delete(user.user_id, conversation_id)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.get(
    "/conversations/{conversation_id}/items",
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
)
async def list_conversation_items(
    conversation_id: ConversationId, user: CurrentUser, services: Tax
) -> list[ConversationItemResponse]:
    items = await services.conversations.items(user.user_id, conversation_id)
    return [ConversationItemResponse.of(item) for item in items]


@router.post(
    "/conversations/{conversation_id}/items",
    status_code=HTTPStatus.CREATED,
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _NOT_FOUND, _INVALID, _UNAVAILABLE),
)
async def link_conversation_item(
    conversation_id: ConversationId,
    body: ConversationItemRequest,
    user: CurrentUser,
    services: Tax,
) -> ConversationItemResponse:
    item = await services.conversations.link(
        user.user_id, conversation_id, body.kind, body.subject_id
    )
    return ConversationItemResponse.of(item)


@router.delete(
    "/conversations/{conversation_id}/items/{item_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
)
async def unlink_conversation_item(
    conversation_id: ConversationId,
    item_id: Annotated[UUID, Path(description="The item's id")],
    user: CurrentUser,
    services: Tax,
) -> Response:
    await services.conversations.unlink(user.user_id, conversation_id, item_id)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.post(
    "/tax-questions",
    status_code=HTTPStatus.ACCEPTED,
    dependencies=[Depends(question_rate_limited)],
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _INVALID, _THROTTLED, _UNAVAILABLE),
)
async def ask_question(body: QuestionRequest, user: CurrentUser, services: Tax) -> QuestionResponse:
    query = await services.questions.ask(
        user.user_id, body.question, tax_year=body.tax_year, conversation_id=body.conversation_id
    )
    return QuestionResponse.of_view(await services.questions.get(user.user_id, query.query_id))


@router.get("/tax-questions", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def list_questions(user: CurrentUser, services: Tax) -> list[QuestionSummaryResponse]:
    return [QuestionSummaryResponse.of(q) for q in await services.questions.recent(user.user_id)]


@router.get(
    "/tax-questions/{query_id}",
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
)
async def get_question(query_id: QueryId, user: CurrentUser, services: Tax) -> QuestionResponse:
    return QuestionResponse.of_view(await services.questions.get(user.user_id, query_id))


@router.get(
    "/tax-conversations/{conversation_id}",
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
)
async def get_conversation(
    conversation_id: ConversationId, user: CurrentUser, services: Tax
) -> list[QuestionResponse]:
    views = await services.questions.conversation(user.user_id, conversation_id)
    return [QuestionResponse.of_view(view) for view in views]


@router.get(
    "/tax-calculation-types",
    responses=problem_responses(_UNAUTHORIZED, _INVALID, _UNAVAILABLE),
)
async def list_calculation_types(
    user: CurrentUser,
    services: Tax,
    tax_year: Annotated[TaxYear | None, Query(description="Pre-fill from this year (A1.5)")] = None,
) -> list[CalculationTypeResponse]:
    offers = await services.calculations.offers(user.user_id, tax_year)
    return [CalculationTypeResponse.of(offer) for offer in offers]


@router.post(
    "/tax-calculations",
    status_code=HTTPStatus.ACCEPTED,
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _INVALID, _UNAVAILABLE),
)
async def request_calculation(
    body: CalculationRequest, user: CurrentUser, services: Tax
) -> CalculationResponse:
    calculation = await services.calculations.request(user.user_id, body.to_request())
    view = await services.calculations.get(user.user_id, calculation.calculation_id)
    return CalculationResponse.of_view(view)


@router.get("/tax-calculations", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def list_calculations(user: CurrentUser, services: Tax) -> list[CalculationSummaryResponse]:
    return [
        CalculationSummaryResponse.of(c) for c in await services.calculations.recent(user.user_id)
    ]


@router.get(
    "/tax-calculations/{calculation_id}",
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
)
async def get_calculation(
    calculation_id: CalculationId, user: CurrentUser, services: Tax
) -> CalculationResponse:
    return CalculationResponse.of_view(
        await services.calculations.get(user.user_id, calculation_id)
    )
