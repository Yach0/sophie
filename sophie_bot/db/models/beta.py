import asyncio
from enum import Enum
from typing import ClassVar, Optional, cast

from beanie import Document, PydanticObjectId, UpdateResponse
from beanie.odm.operators.find.comparison import NE
from beanie.odm.operators.update.general import Set, Unset
from beanie.odm.queries.update import UpdateMany

from sophie_bot.db.models._link_type import Link
from sophie_bot.db.models.chat import ChatModel

_set_mode_lock: asyncio.Lock = asyncio.Lock()


class PreferredMode(Enum):
    auto = 0
    stable = 1
    beta = 2


class CurrentMode(Enum):
    stable = 1
    beta = 2


class BetaModeModel(Document):
    chat: Link[ChatModel]
    preferred_mode: PreferredMode = PreferredMode.auto
    mode: CurrentMode | None = None

    class Settings:
        name = "beta_mode"
        indexes: ClassVar = ["chat.$id"]

    @staticmethod
    async def all_chats_reset_current_mode():
        query = BetaModeModel.find(NE(BetaModeModel.mode, None)).update(Set({BetaModeModel.mode: None}))
        await cast(UpdateMany, query)

    @staticmethod
    async def beta_mode_chats_count():
        return await BetaModeModel.find(BetaModeModel.mode == CurrentMode.beta).count()

    @staticmethod
    async def set_mode(chat_iid: PydanticObjectId, new_mode: CurrentMode) -> "BetaModeModel":
        async with _set_mode_lock:
            return await BetaModeModel.find_one(BetaModeModel.chat.id == chat_iid).upsert(
                Set({BetaModeModel.mode: new_mode}),
                on_insert=BetaModeModel(
                    chat=chat_iid,
                    mode=new_mode,
                ),
                response_type=UpdateResponse.NEW_DOCUMENT,
            )

    @staticmethod
    async def set_preferred_mode(chat_iid: PydanticObjectId, new_mode: PreferredMode) -> "BetaModeModel":
        return await BetaModeModel.find_one(BetaModeModel.chat.id == chat_iid).upsert(
            Set({BetaModeModel.preferred_mode: new_mode}),
            Unset({BetaModeModel.mode: 1}),
            on_insert=BetaModeModel(
                chat=chat_iid,
                preferred_mode=new_mode,
            ),
            response_type=UpdateResponse.NEW_DOCUMENT,
        )

    @staticmethod
    async def get_by_chat_iid(chat_iid: PydanticObjectId) -> Optional["BetaModeModel"]:
        return await BetaModeModel.find_one(BetaModeModel.chat.id == chat_iid)
