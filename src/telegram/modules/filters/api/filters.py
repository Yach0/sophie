from __future__ import annotations

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status

from sophie_bot.db.models.filters import FiltersModel
from sophie_bot.services.rest import ServicesDep
from sophie_bot.utils.api.dependencies import ChangeInfoAdminDep, ChatDep, ReadAdminDep
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event

from .dependencies import require_filters_feature
from .schemas import FilterCreate, FilterResponse, FiltersResponse, FilterUpdate
from .utils import build_filter_response, validate_filter_actions, validate_filter_handler

router = APIRouter(
    prefix="/chats/{chat_iid}/filters",
    tags=["filters"],
    dependencies=[Depends(require_filters_feature)],
)


@router.get("", response_model=FiltersResponse)
async def list_filters(
    chat: ChatDep,
    _user: ReadAdminDep,
    services: ServicesDep,
) -> FiltersResponse:
    filter_items = await FiltersModel.get_filters(chat.iid) or []
    return FiltersResponse(
        filters=[
            build_filter_response(
                filter_item,
                services.modules.actions,
                services.modules.action_handlers,
            )
            for filter_item in filter_items
        ]
    )


@router.get("/{filter_id}", response_model=FilterResponse)
async def get_filter(
    chat: ChatDep,
    filter_id: PydanticObjectId,
    _user: ReadAdminDep,
    services: ServicesDep,
) -> FilterResponse:
    filter_item = await FiltersModel.get_by_id(filter_id)
    if not filter_item or filter_item.chat.to_ref().id != chat.iid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Filter not found")

    return build_filter_response(
        filter_item,
        services.modules.actions,
        services.modules.action_handlers,
    )


@router.post("", response_model=FilterResponse, status_code=status.HTTP_201_CREATED)
async def create_filter(
    chat: ChatDep,
    payload: FilterCreate,
    user: ChangeInfoAdminDep,
    services: ServicesDep,
) -> FilterResponse:
    await validate_filter_handler(chat.iid, payload.handler)
    validated_actions = validate_filter_actions(
        payload.actions,
        services.modules.actions,
    )

    filter_item = FiltersModel(
        chat=chat,
        handler=payload.handler.strip(),
        version=2,
        action=None,
        actions=validated_actions,
    )
    await filter_item.insert()
    await log_event(chat, user, LogEvent.FILTER_SAVED, {"keyword": filter_item.handler})

    return build_filter_response(
        filter_item,
        services.modules.actions,
        services.modules.action_handlers,
    )


@router.patch("/{filter_id}", response_model=FilterResponse)
async def update_filter(
    chat: ChatDep,
    filter_id: PydanticObjectId,
    payload: FilterUpdate,
    user: ChangeInfoAdminDep,
    services: ServicesDep,
) -> FilterResponse:
    filter_item = await FiltersModel.get_by_id(filter_id)
    if not filter_item or filter_item.chat.to_ref().id != chat.iid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Filter not found")

    if payload.handler is not None:
        await validate_filter_handler(chat.iid, payload.handler, exclude_filter_id=filter_id)
        filter_item.handler = payload.handler.strip()

    if payload.actions is not None:
        filter_item.actions = validate_filter_actions(
            payload.actions,
            services.modules.actions,
        )
        filter_item.action = None
        filter_item.version = 2

    await filter_item.save()
    await log_event(chat, user, LogEvent.FILTER_SAVED, {"keyword": filter_item.handler})

    return build_filter_response(
        filter_item,
        services.modules.actions,
        services.modules.action_handlers,
    )


@router.delete("/{filter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_filter(
    chat: ChatDep,
    filter_id: PydanticObjectId,
    user: ChangeInfoAdminDep,
) -> Response:
    filter_item = await FiltersModel.get_by_id(filter_id)
    if not filter_item or filter_item.chat.to_ref().id != chat.iid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Filter not found")

    handler = filter_item.handler
    await filter_item.delete()
    await log_event(chat, user, LogEvent.FILTER_DELETED, {"keyword": handler})

    return Response(status_code=status.HTTP_204_NO_CONTENT)
