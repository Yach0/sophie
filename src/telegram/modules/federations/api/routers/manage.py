from __future__ import annotations

from typing import Annotated, cast

from beanie.odm.fields import ExpressionField
from fastapi import APIRouter, Depends, HTTPException, status

from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.db.models.federations import Federation
from sophie_bot.services.rest import get_services
from sophie_bot.utils.api.auth import CurrentAuth, rest_require_admin
from src.telegram.modules.federations.services import FederationManageService
from src.telegram.services.application import ApplicationServices

from ..schemas import (
    FederationCreate,
    FederationDetailResponse,
    FederationLogChannelUpdate,
    FederationSummaryResponse,
    FederationUpdate,
)
from .common import _require_federation_access, _require_federation_owner

router = APIRouter()
ServicesDep = Annotated[ApplicationServices, Depends(get_services)]
require_destination_admin = rest_require_admin()


def _federation_summary(federation: Federation) -> FederationSummaryResponse:
    return FederationSummaryResponse(
        fed_id=federation.fed_id,
        fed_name=federation.fed_name,
        creator_iid=federation.creator.ref.id,
        log_chat_iid=federation.log_chat.ref.id if federation.log_chat else None,
    )


def _federation_detail(federation: Federation) -> FederationDetailResponse:
    chat_iids = [chat.ref.id for chat in federation.chats] if federation.chats else []
    return FederationDetailResponse(
        fed_id=federation.fed_id,
        fed_name=federation.fed_name,
        creator_iid=federation.creator.ref.id,
        log_chat_iid=federation.log_chat.ref.id if federation.log_chat else None,
        chat_iids=chat_iids,
        subscribed_fed_ids=federation.subscribed or [],
    )


@router.get("", response_model=list[FederationSummaryResponse])
async def list_federations(
    auth: CurrentAuth,
) -> list[FederationSummaryResponse]:
    owned_federations = await Federation.find(Federation.creator.id == auth.user.iid).to_list()
    # `admins` holds DBRefs, so the filter must address `admins.$id`; comparing the field to a bare
    # ObjectId renders `{"admins": ...}` and never matches. The `Link[T] = T` alias hides the
    # class-level ExpressionField from the checker, which sees a plain list here.
    admin_federations = await Federation.find(cast(ExpressionField, Federation.admins).id == auth.user.iid).to_list()

    unique_federations: dict[str, Federation] = {federation.fed_id: federation for federation in owned_federations}
    for federation in admin_federations:
        unique_federations.setdefault(federation.fed_id, federation)

    federations_list = list(unique_federations.values())
    return [_federation_summary(federation) for federation in federations_list]


@router.post("", response_model=FederationSummaryResponse, status_code=status.HTTP_201_CREATED)
async def create_federation(
    payload: FederationCreate,
    auth: CurrentAuth,
) -> FederationSummaryResponse:
    federation = await FederationManageService.create_federation(payload.name, auth.user.iid)
    if not federation:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unable to create federation")
    return _federation_summary(federation)


@router.get("/{fed_id}", response_model=FederationDetailResponse)
async def get_federation(
    fed_id: str,
    auth: CurrentAuth,
) -> FederationDetailResponse:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_access(federation, auth)
    return _federation_detail(federation)


@router.patch("/{fed_id}", response_model=FederationSummaryResponse)
async def update_federation(
    fed_id: str,
    payload: FederationUpdate,
    auth: CurrentAuth,
) -> FederationSummaryResponse:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_owner(federation, auth)

    updates: dict[str, str] = {}
    if payload.name:
        updates["fed_name"] = payload.name

    if updates:
        await FederationManageService.update_federation(federation, updates)

    return _federation_summary(federation)


@router.delete("/{fed_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_federation(
    fed_id: str,
    auth: CurrentAuth,
    services: ServicesDep,
) -> None:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_owner(federation, auth)
    await FederationManageService.delete_federation(federation, redis=services.redis)


@router.post("/{fed_id}/log-channel", status_code=status.HTTP_204_NO_CONTENT)
async def set_federation_log_channel(
    fed_id: str,
    payload: FederationLogChannelUpdate,
    auth: CurrentAuth,
    services: ServicesDep,
) -> None:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_owner(federation, auth)

    if federation.log_chat:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Log channel already set")

    chat = await ChatModel.get_by_iid(payload.chat_iid)
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
    if chat.type not in {ChatType.group, ChatType.supergroup, ChatType.channel}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Log destination must be a group or channel"
        )
    await require_destination_admin(chat, auth, services)

    await FederationManageService.set_federation_log_channel(federation, chat.iid)


@router.delete("/{fed_id}/log-channel", status_code=status.HTTP_204_NO_CONTENT)
async def unset_federation_log_channel(
    fed_id: str,
    auth: CurrentAuth,
) -> None:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_owner(federation, auth)

    if not federation.log_chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log channel not set")

    await FederationManageService.remove_federation_log_channel(federation)
