from __future__ import annotations

from aiogram.dispatcher.event.handler import CallbackType
from stfu_tg import Template

from sophie_bot.constants import AI_EMOJI
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.shared.utils.feature_flags import FeatureType, is_enabled, set_chat_override
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.utils_.status_handler import StatusBoolHandlerABC
from src.telegram.utils import flags


class AIFeatureSetting(StatusBoolHandlerABC):
    feature: FeatureType

    async def get_status(self) -> bool:
        return await is_enabled(self.feature, chat_tid=self.connection.tid, redis=self.services.redis)

    async def set_status(self, new_status: bool) -> None:
        await set_chat_override(self.feature, self.connection.tid, new_status, redis=self.services.redis)


@flags.handler_help(description=l_("Controls AI chat summaries."))
class AIChatSummariesSetting(AIFeatureSetting):
    header_text = l_(lambda: Template(_("{ai_emoji} AI Chat Summaries"), ai_emoji=AI_EMOJI).to_html())
    change_command = "ai_summaries"
    feature = "ai_chat_summaries"

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("ai_summaries"), UserRestricting(admin=True)


@flags.handler_help(description=l_("Controls automatic pinning of AI chat summaries."))
class AIChatSummariesPinSetting(AIFeatureSetting):
    header_text = l_(lambda: Template(_("{ai_emoji} Pin AI Chat Summaries"), ai_emoji=AI_EMOJI).to_html())
    change_command = "ai_summaries_pin"
    feature = "ai_chat_summaries_pin"

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("ai_summaries_pin"), UserRestricting(admin=True)


@flags.handler_help(description=l_("Controls AI note title generation."))
class AINoteTitlesSetting(AIFeatureSetting):
    header_text = l_(lambda: Template(_("{ai_emoji} AI Note Titles"), ai_emoji=AI_EMOJI).to_html())
    change_command = "ai_note_titles"
    feature = "ai_note_titles"

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("ai_note_titles"), UserRestricting(admin=True)
