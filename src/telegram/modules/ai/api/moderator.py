from __future__ import annotations

from fastapi import APIRouter

from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.db.models.ai.ai_moderator import AIModeratorModel
from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.api.dependencies import ChatDep, RestrictAdminDep
from src.telegram.modules.ai.utils.ai_mode import get_chat_mode
from src.telegram.modules.ai.utils.moderation.settings import get_enabled, get_levels
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event

from .schemas import ModeratorSettingsResponse, ModeratorSettingsUpdate

router = APIRouter(prefix="/chats/{chat_iid}/moderator", tags=["ai_moderator"])


@router.get("", response_model=ModeratorSettingsResponse)
async def get_moderator_settings(
    chat: ChatDep,
    _user: RestrictAdminDep,
) -> ModeratorSettingsResponse:
    settings = await AIModeratorModel.find_one(AIModeratorModel.chat.id == chat.iid)
    return await _settings_response(chat, settings)


@router.patch("", response_model=ModeratorSettingsResponse)
async def update_moderator_settings(
    chat: ChatDep,
    data: ModeratorSettingsUpdate,
    user: RestrictAdminDep,
) -> ModeratorSettingsResponse:
    changes = data.model_dump(exclude_unset=True)
    settings = await AIModeratorModel.update_fields(chat, changes)
    await log_event(chat, user, LogEvent.MODERATOR_SETTINGS_UPDATED, changes)
    return await _settings_response(chat, settings)


async def _settings_response(chat: ChatModel, settings: AIModeratorModel | None) -> ModeratorSettingsResponse:
    mode = await get_chat_mode(chat.iid, AIMode.disabled)
    values = {category.value: level for category, level in get_levels(settings).items()}
    return ModeratorSettingsResponse(enabled=get_enabled(settings, mode), **values)
