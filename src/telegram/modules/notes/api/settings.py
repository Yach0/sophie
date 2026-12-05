from fastapi import APIRouter

from sophie_bot.db.models.privatenotes import PrivateNotesModel
from sophie_bot.utils.api.dependencies import ChangeInfoAdminDep, ChatDep, ReadAdminDep
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event

from .schemas import NoteSettingsResponse, NoteSettingsUpdate

router = APIRouter()


@router.get("/settings")
async def get_note_settings(chat: ChatDep, _user: ReadAdminDep) -> NoteSettingsResponse:
    return NoteSettingsResponse(enabled=await PrivateNotesModel.get_state(chat.iid))


@router.patch("/settings")
async def update_note_settings(
    chat: ChatDep, update: NoteSettingsUpdate, user: ChangeInfoAdminDep
) -> NoteSettingsResponse:
    await PrivateNotesModel.set_state(chat.iid, update.enabled)
    await log_event(chat, user, LogEvent.NOTE_SETTINGS_UPDATED, {"enabled": update.enabled})
    return NoteSettingsResponse(enabled=update.enabled)
