from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.disabling import DisablingModel
from sophie_bot.services.rest import ServicesDep
from sophie_bot.utils.api.auth import get_current_user
from sophie_bot.utils.api.dependencies import ChatDep, ReadAdminDep

from .schemas import DisableableResponse, DisabledResponse

router = APIRouter()


@router.get("/chats/{chat_iid}/disabling", response_model=DisabledResponse)
async def get_disabled_commands(
    chat: ChatDep,
    _user: ReadAdminDep,
) -> DisabledResponse:
    disabled = await DisablingModel.get_disabled(chat.iid)
    return DisabledResponse(disabled=disabled)


@router.get("/catalog/disableable", response_model=DisableableResponse)
async def get_disableable_commands(
    _user: Annotated[ChatModel, Depends(get_current_user)],
    services: ServicesDep,
) -> DisableableResponse:
    return DisableableResponse(disableable=sorted(services.modules.disableable_commands))
