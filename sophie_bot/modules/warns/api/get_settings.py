from fastapi import APIRouter

from sophie_bot.db.models.warns import WarnSettingsModel
from sophie_bot.utils.api.dependencies import ChatDep, ReadAdminDep

from .schemas import WarnSettingsResponse

router = APIRouter(tags=["warns"])


@router.get("/chats/{chat_iid}/warns/settings", response_model=WarnSettingsResponse)
async def get_warn_settings(
    chat: ChatDep,
    _current_user: ReadAdminDep,
) -> WarnSettingsResponse:
    settings = await WarnSettingsModel.get_or_create(chat.iid)
    return WarnSettingsResponse.model_validate(settings)
