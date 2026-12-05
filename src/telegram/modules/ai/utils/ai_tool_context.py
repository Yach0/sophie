from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from beanie import PydanticObjectId

from sophie_bot.db.models.ai.ai_mode import AIMode
from src.telegram.middlewares.connections import ChatConnection
from src.telegram.modules.ai.utils.media.image_generation import ImageGenerationSession
from src.telegram.modules.ai.utils.memory.memory_edits import MemoryEditRequest
from src.telegram.services.application import ApplicationServices

ResearchProgressStage = Literal["planning", "searching", "reviewing", "summarizing"]
ResearchProgressCallback = Callable[[ResearchProgressStage], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class SophieAIToolContext:
    connection: ChatConnection
    chat_tid: int
    chat_iid: PydanticObjectId
    services: ApplicationServices
    mode: AIMode = AIMode.support
    user_text: str | None = None
    topic_id: int | None = None
    reply_to_message_id: int | None = None
    research_progress_callback: ResearchProgressCallback | None = None
    user_tid: int | None = None  # Telegram user ID of the person who triggered this AI call
    speaker_reference_encoder: Callable[[int], str] | None = None
    speaker_reference_decoder: Callable[[str], str] | None = None
    message_author_tids: frozenset[int] = frozenset()
    memory_edit: MemoryEditRequest | None = None
    image_generation: ImageGenerationSession | None = None
