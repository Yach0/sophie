from __future__ import annotations

from beanie import PydanticObjectId
from fastapi import APIRouter

from sophie_bot.db.models.notes import NoteModel
from sophie_bot.services.rest import ServicesDep
from sophie_bot.utils.api.dependencies import ChatDep, ReadAdminDep
from src.telegram.services.telegram_media import TelegramMediaService

from .schemas import NoteResponse, NotesListResponse, NoteSummaryResponse
from .utils import get_chat_note

router = APIRouter()


@router.get("", response_model=NotesListResponse)
async def list_notes(
    chat: ChatDep,
    _user: ReadAdminDep,
    services: ServicesDep,
) -> NotesListResponse:
    notes = await NoteModel.get_chat_notes(chat.iid)

    texts = [note.text for note in notes]
    media_service = TelegramMediaService(services.bot, services.redis)
    media_result = await media_service.resolve_media_from_texts(texts)

    note_responses = [NoteSummaryResponse.from_model(note) for note in notes]

    return NotesListResponse(notes=note_responses, resolved_media=media_result.resolved)


@router.get("/{note_id}", response_model=NoteResponse)
async def get_note(
    chat: ChatDep,
    note_id: PydanticObjectId,
    _user: ReadAdminDep,
    services: ServicesDep,
) -> NoteResponse:
    note = await get_chat_note(chat, note_id)

    media_service = TelegramMediaService(services.bot, services.redis)
    media_result = await media_service.resolve_media_from_texts([note.text])

    response = NoteResponse.from_model(note)
    response.resolved_media = media_result.resolved
    return response
