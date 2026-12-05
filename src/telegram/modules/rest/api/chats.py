from __future__ import annotations

from asyncio import Semaphore, gather
from typing import Annotated

from aiogram.types import ResultChatMemberUnion
from beanie import PydanticObjectId
from beanie.odm.operators.find.comparison import In
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.db.models.chat_admin import ChatAdminModel
from sophie_bot.services.rest import ServicesDep
from sophie_bot.utils.api.auth import CurrentAuth, get_current_user, is_operator_auth, verify_admin_snapshot
from src.telegram.modules.utils_.admin import get_admin_record, get_user_adminships

router = APIRouter(prefix="/chats", tags=["chats"])


class ChatResponse(BaseModel):
    chat_tid: int
    chat_iid: PydanticObjectId
    title: str
    username: str | None
    photo_url: str | None
    permissions: ResultChatMemberUnion


class ChatSyncRequest(BaseModel):
    chat_iid: PydanticObjectId | None = None


async def get_admin_chats(admins: list[ChatAdminModel]) -> dict[PydanticObjectId, ChatModel]:
    chat_ids = [admin.chat.to_ref().id for admin in admins]
    if not chat_ids:
        return {}
    chats = await ChatModel.find(In(ChatModel.iid, chat_ids)).to_list()
    return {chat.iid: chat for chat in chats}


@router.get("")
async def get_user_chats(user: Annotated[ChatModel, Depends(get_current_user)]) -> list[ChatResponse]:
    admins = await get_user_adminships(user)
    chats = await get_admin_chats(admins)
    return [
        ChatResponse(
            chat_iid=chat.iid,
            chat_tid=chat.tid,
            title=chat.first_name_or_title,
            username=chat.username,
            photo_url=None,
            permissions=admin.member,
        )
        for admin in admins
        if (chat := chats.get(admin.chat.to_ref().id)) is not None
    ]


@router.post("/sync", status_code=204)
async def sync_chats(auth: CurrentAuth, services: ServicesDep, data: ChatSyncRequest | None = None) -> None:
    if data and data.chat_iid:
        chat = await ChatModel.get_by_iid(data.chat_iid)
        if chat is None or chat.type not in {ChatType.group, ChatType.supergroup, ChatType.channel}:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not is_operator_auth(auth.user, auth.scopes) and not await get_admin_record(chat, auth.user):
            raise HTTPException(status_code=403, detail="You are not an admin in this chat")
        await verify_admin_snapshot(chat, services, force=True)
        return

    chats = await get_admin_chats(await get_user_adminships(auth.user))
    semaphore = Semaphore(5)

    async def sync_chat(chat: ChatModel) -> None:
        async with semaphore:
            await verify_admin_snapshot(chat, services, force=True)

    await gather(*(sync_chat(chat) for chat in chats.values()))
