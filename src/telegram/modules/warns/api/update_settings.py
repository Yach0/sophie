from collections.abc import Mapping

from fastapi import APIRouter, HTTPException

from sophie_bot.db.models.warns import WarnSettingsModel
from sophie_bot.services.rest import ServicesDep
from sophie_bot.utils.api.dependencies import ChatDep, RestrictAdminDep
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event
from src.telegram.shared.action_registry import normalize_action_data
from src.telegram.shared.actions import ActionDefinition, ActionValidationError, StoredAction

from .schemas import WarnSettingsResponse, WarnSettingsUpdate

router = APIRouter(tags=["warns"])


def validate_warn_actions(actions: list[StoredAction], registry: Mapping[str, ActionDefinition]) -> list[StoredAction]:
    try:
        return [
            StoredAction(
                name=action.name,
                data=normalize_action_data(registry, action.name, action.data or {}, capability="warn"),
            )
            for action in actions
        ]
    except ActionValidationError as error:
        raise HTTPException(status_code=422, detail=error.detail) from error


@router.patch("/chats/{chat_iid}/warns/settings")
async def update_warn_settings(
    chat: ChatDep,
    update: WarnSettingsUpdate,
    user: RestrictAdminDep,
    services: ServicesDep,
) -> WarnSettingsResponse:
    settings = await WarnSettingsModel.get_or_create(chat.iid)

    if update.max_warns is not None:
        settings.max_warns = update.max_warns
    if "expiration_seconds" in update.model_fields_set:
        settings.expiration_seconds = update.expiration_seconds
    if update.on_each_warn_actions is not None:
        settings.on_each_warn_actions = validate_warn_actions(update.on_each_warn_actions, services.modules.actions)
    if update.on_max_warn_actions is not None:
        settings.on_max_warn_actions = validate_warn_actions(update.on_max_warn_actions, services.modules.actions)

    await settings.save()
    await log_event(chat, user, LogEvent.WARN_SETTINGS_UPDATED, {"fields": sorted(update.model_fields_set)})
    return WarnSettingsResponse.model_validate(settings)
