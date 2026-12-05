from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from aiogram.fsm.context import FSMContext
from beanie import PydanticObjectId
from redis.asyncio import Redis

from sophie_bot.db.models.ai.ai_evidence_memory import AIEvidenceMemoryModel
from sophie_bot.db.models.ai.ai_mode import AIMode, AIModeModel
from sophie_bot.db.models.chat import ChatModel, ChatType
from src.telegram.modules.ai.utils.ai_help_mode import is_help_mode
from src.telegram.modules.ai.utils.cache_messages import get_cached_messages, reset_messages, reset_modern_context
from src.telegram.modules.ai.utils.memory.evidence_memory import clear_memory, mutate_memory


@dataclass(frozen=True, slots=True)
class ModeCapabilities:
    """Everything the AI is allowed to do in a chat, derived from its mode.

    Resolved on every read rather than stored, so changing this table changes behaviour for all
    chats at once. The agent may never write or delete notes in any mode.
    """

    chatbot_for_users: bool
    trigger_on_reply: bool
    proactive_replies: bool
    notes_read: bool
    memory: bool
    moderator: bool
    message_cache: bool
    sophie_inspect: bool

    @property
    def ai_enabled(self) -> bool:
        return self is not _DISABLED


_DISABLED = ModeCapabilities(
    chatbot_for_users=False,
    trigger_on_reply=False,
    proactive_replies=False,
    notes_read=False,
    memory=False,
    moderator=False,
    message_cache=False,
    sophie_inspect=False,
)

_CAPABILITIES: Mapping[AIMode, ModeCapabilities] = {
    AIMode.disabled: _DISABLED,
    AIMode.entertainment: ModeCapabilities(
        chatbot_for_users=True,
        trigger_on_reply=True,
        proactive_replies=True,
        notes_read=True,
        memory=True,
        moderator=False,
        message_cache=True,
        sophie_inspect=False,
    ),
    # Moderation is the privacy mode: no message history is retained at all.
    AIMode.moderation: ModeCapabilities(
        chatbot_for_users=False,
        trigger_on_reply=False,
        proactive_replies=False,
        notes_read=False,
        memory=False,
        moderator=True,
        message_cache=False,
        sophie_inspect=False,
    ),
    AIMode.support: ModeCapabilities(
        chatbot_for_users=True,
        trigger_on_reply=True,
        proactive_replies=False,
        notes_read=True,
        memory=False,
        moderator=True,
        message_cache=True,
        sophie_inspect=False,
    ),
    # Private chats have nothing to moderate and no chat notes of their own.
    AIMode.sophie_pm: ModeCapabilities(
        chatbot_for_users=True,
        trigger_on_reply=True,
        proactive_replies=False,
        notes_read=False,
        memory=False,
        moderator=False,
        message_cache=True,
        sophie_inspect=False,
    ),
    AIMode.sophie_help: ModeCapabilities(
        chatbot_for_users=True,
        trigger_on_reply=True,
        proactive_replies=False,
        notes_read=False,
        memory=False,
        moderator=False,
        message_cache=True,
        sophie_inspect=True,
    ),
}


def get_capabilities(mode: AIMode) -> ModeCapabilities:
    return _CAPABILITIES[mode]


async def get_chat_mode(chat_iid: PydanticObjectId, default: AIMode = AIMode.support) -> AIMode:
    """The chat's mode, or ``default`` when it never picked one.

    The default differs by caller on purpose: a group that never picked a mode has AI off, while
    code that resolves a model has already established the AI is allowed to run, so it wants a
    usable tier rather than ``disabled``.
    """
    mode = await AIModeModel.get_mode(chat_iid)
    return mode or default


async def resolve_chat_mode(chat: ChatModel, state: FSMContext | None = None) -> AIMode:
    """The mode governing what the AI may do in a chat.

    Private chats never store a mode: they are on the PM assistant, or on the Sophie-help assistant
    for as long as the AI session entered from /help lasts. Without an FSM state — schedulers and
    other background work — a private chat is on the plain PM assistant.
    """
    if chat.type == ChatType.private:
        help_mode = await is_help_mode(state)
        return AIMode.sophie_help if help_mode else AIMode.sophie_pm
    return await get_chat_mode(chat.iid, AIMode.disabled)


async def resolve_chat_capabilities(chat: ChatModel, state: FSMContext | None = None) -> ModeCapabilities:
    return get_capabilities(await resolve_chat_mode(chat, state))


async def set_chat_mode(chat: ChatModel, mode: AIMode, *, redis: Redis) -> None:
    await AIModeModel.set_mode(chat, mode)

    if not get_capabilities(mode).memory and await AIEvidenceMemoryModel.find_one(
        AIEvidenceMemoryModel.chat.id == chat.iid
    ):
        await mutate_memory(chat, clear_memory, redis=redis)

    if not get_capabilities(mode).memory and any(
        message.eligible_for_memory for message in await get_cached_messages(chat.tid, redis=redis)
    ):
        # The shared history may exist before the first writer batch creates a document.
        await reset_modern_context(chat.tid, redis=redis)

    # Entering a mode that keeps no history must not leave the previous mode's messages behind.
    reset_history = not get_capabilities(mode).message_cache
    if reset_history:
        await reset_messages(chat.tid, redis=redis)
        await reset_modern_context(chat.tid, redis=redis)
