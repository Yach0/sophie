from __future__ import annotations

from beanie import PydanticObjectId
from fastapi import APIRouter, Response, status

from sophie_bot.utils.api.dependencies import ChangeInfoAdminDep, ChatDep
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event

from .utils import get_chat_note

router = APIRouter()


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    chat: ChatDep,
    note_id: PydanticObjectId,
    user: ChangeInfoAdminDep,
) -> Response:
    note = await get_chat_note(chat, note_id)

    note_names = note.names
    await note.delete()
    await log_event(chat.tid, user.tid, LogEvent.NOTE_DELETED, {"note_names": note_names})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
