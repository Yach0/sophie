from __future__ import annotations

from typing import Annotated

from aiogram.enums import ChatMemberStatus
from beanie import PydanticObjectId
from beanie.odm.operators.find.comparison import In
from fastapi import APIRouter, Depends, HTTPException, status

from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.services.rest import get_services
from sophie_bot.utils.api.auth import CurrentAuth, is_operator_auth
from src.telegram.modules.federations.services import FederationChatService, FederationManageService
from src.telegram.modules.utils_.admin import get_admin_record
from src.telegram.services.application import ApplicationServices

from ..schemas import FederationChatAdd, FederationChatResponse
from .common import _require_federation_access

router = APIRouter()
ServicesDep = Annotated[ApplicationServices, Depends(get_services)]


@router.get("/{fed_id}/chats", response_model=list[FederationChatResponse])
async def list_federation_chats(
    fed_id: str,
    auth: CurrentAuth,
) -> list[FederationChatResponse]:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_access(federation, auth)

    if not federation.chats:
        return []

    chat_iids = [chat_link.to_ref().id for chat_link in federation.chats]
    chats = await ChatModel.find(In(ChatModel.iid, chat_iids)).to_list()
    return [
        FederationChatResponse(
            chat_iid=chat_model.iid,
            title=chat_model.first_name_or_title,
            username=chat_model.username,
        )
        for chat_model in chats
        if chat_model.type != ChatType.channel
    ]


@router.post("/{fed_id}/chats", status_code=status.HTTP_204_NO_CONTENT)
async def add_chat_to_federation(
    fed_id: str,
    payload: FederationChatAdd,
    auth: CurrentAuth,
    services: ServicesDep,
) -> None:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")

    # Verify the caller is the federation owner (operators bypass this check)
    if not is_operator_auth(auth.user, auth.scopes):
        creator = await federation.creator.fetch()
        if not isinstance(creator, ChatModel) or creator.iid != auth.user.iid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must be the federation owner to add chats",
            )

    chat = await ChatModel.get_by_iid(payload.chat_iid)
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
    if chat.type == ChatType.channel:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Channels cannot join federations"
        )

    # Verify the caller owns (is the creator of) the chat being added
    if not is_operator_auth(auth.user, auth.scopes):
        admin_record = await get_admin_record(chat, auth.user)
        if admin_record is None or admin_record.member.status != ChatMemberStatus.CREATOR:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must be the chat owner to add it to a federation",
            )

    existing_federation = await FederationManageService.get_federation_for_chat(chat.iid, redis=services.redis)
    if existing_federation:
        if existing_federation.fed_id == federation.fed_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Chat already in this federation")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Chat already in another federation")

    joined = await FederationChatService.add_chat_to_federation(federation, chat.iid, redis=services.redis)
    if not joined:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Chat already in this federation")


@router.delete("/{fed_id}/chats/{chat_iid}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_chat_from_federation(
    fed_id: str,
    chat_iid: PydanticObjectId,
    auth: CurrentAuth,
    services: ServicesDep,
) -> None:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")

    # Verify the caller is the federation owner (operators bypass this check)
    if not is_operator_auth(auth.user, auth.scopes):
        creator = await federation.creator.fetch()
        if not isinstance(creator, ChatModel) or creator.iid != auth.user.iid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must be the federation owner to remove chats",
            )

    chat = await ChatModel.get_by_iid(chat_iid)
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")

    existing_federation = await FederationManageService.get_federation_for_chat(chat.iid, redis=services.redis)
    if not existing_federation or existing_federation.fed_id != federation.fed_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat is not in this federation")

    removed = await FederationChatService.remove_chat_from_federation(federation, chat.iid, redis=services.redis)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat is not in this federation")
