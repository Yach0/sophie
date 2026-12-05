from __future__ import annotations

from typing import cast

from beanie import PydanticObjectId

from sophie_bot.db.models import ChatModel, NoteModel
from src.shared.utils.logger import log
from src.telegram.modules.ai.utils.ai_mode import resolve_chat_capabilities
from src.telegram.modules.utils_.scheduler.chat_language import UseChatLanguage
from src.telegram.modules.utils_.scheduler.for_chats import ForChats
from src.telegram.services.application import ApplicationServices
from src.telegram.utils.notes_search import update_note_embedding


class GenerateNoteEmbeddings:
    def __init__(self, services: ApplicationServices) -> None:
        self.services = services

    async def process_chat(self, chat: ChatModel) -> None:
        chat_notes = NoteModel.find(NoteModel.chat.id == chat.iid)
        async for note in chat_notes:  # skipcq: PYL-E1133
            updated = await update_note_embedding(note, redis=self.services.redis)
            if updated:
                log.debug("notes_rag: updated note embedding", chat=chat.tid, note=note.names)

    async def handle(self) -> None:
        async for chat in ForChats():
            if not (await resolve_chat_capabilities(chat)).ai_enabled:
                log.debug("notes_rag: AI features are not enabled, skipping", chat=chat.tid)
                continue
            async with UseChatLanguage(cast(PydanticObjectId, chat.id), locales=self.services.locales):
                await self.process_chat(chat)
