from beanie import PydanticObjectId
from fastapi import HTTPException

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.notes import NoteModel


async def get_chat_note(chat: ChatModel, note_id: PydanticObjectId) -> NoteModel:
    note = await NoteModel.get(note_id)
    if note is not None:
        belongs_to_chat = note.chat.to_ref().id == chat.iid if note.chat else note.chat_tid == chat.tid
        if belongs_to_chat:
            return note
    raise HTTPException(status_code=404, detail="Note not found")
