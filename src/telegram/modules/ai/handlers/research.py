from __future__ import annotations

from typing import Any, cast

from aiogram import Bot
from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import Message
from ass_tg.types import TextArg
from stfu_tg import Doc

from sophie_bot.utils.ai_features import AI_FEATURE_RESEARCH
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.middlewares.connections import ConnectionsMiddleware
from src.telegram.modules.ai.filters.ai_mode import AICapabilityFilter
from src.telegram.modules.ai.filters.quota import AIQuotaFilter
from src.telegram.modules.ai.utils.ai_errors import (
    AIErrorContext,
    AIRequestFailed,
    ai_error_boundary,
    ai_request_failed_message,
)
from src.telegram.modules.ai.utils.ai_header import build_ai_progress_doc
from src.telegram.modules.ai.utils.chatbot_response import build_chatbot_header
from src.telegram.modules.ai.utils.delivery.ai_send import send_ai_rich_message
from src.telegram.modules.ai.utils.delivery.rich_delivery import with_photo_url_fallback
from src.telegram.modules.ai.utils.research import (
    ResearchProgressStage,
    build_research_doc,
    random_research_progress_text,
    run_research_workflow,
)
from src.telegram.modules.connections.utils.connection import set_connected_chat
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


class ResearchProgressMessage:
    def __init__(self, message: Message, bot: Bot) -> None:
        self.message = message
        self.bot = bot

    @classmethod
    async def send(cls, source_message: Message) -> ResearchProgressMessage:
        message = await send_ai_rich_message(source_message, build_ai_progress_doc(_("Starting the research...")))
        return cls(message, cast(Bot, source_message.bot))

    async def update(self, stage: ResearchProgressStage) -> None:
        doc = build_ai_progress_doc(random_research_progress_text(stage))
        await with_photo_url_fallback(
            doc.to_rich(),
            lambda rich_message: self.bot.edit_message_text(
                rich_message=rich_message,
                chat_id=self.message.chat.id,
                message_id=self.message.message_id,
                disable_web_page_preview=True,
            ),
        )

    async def send_final(self, doc: Doc) -> Message:
        return cast(
            Message,
            await with_photo_url_fallback(
                doc.to_rich(),
                lambda rich_message: self.bot.edit_message_text(
                    rich_message=rich_message,
                    chat_id=self.message.chat.id,
                    message_id=self.message.message_id,
                    disable_web_page_preview=True,
                ),
            ),
        )


@flags.args(
    text=TextArg(l_("Research topic")),
)
@flags.handler_help(description=l_("Research a topic using multistage web search and return a summary with sources."))
@flags.status(value="typing")
@flags.ai_cache(cache_handler_result=True)
@flags.disableable(name="research")
class ResearchCmd(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("research"),
            AICapabilityFilter(),
            AIQuotaFilter(AI_FEATURE_RESEARCH),
        )

    @ai_error_boundary(AIErrorContext(operation="research", origin="explicit"))
    async def handle(self) -> Any:
        # Disconnect from any connected group before running research so that quota
        # is charged to the private chat, not the connected group.
        if self.event.chat.type == "private" and self.connection.is_connected and self.event.from_user:
            await set_connected_chat(self.event.from_user.id, None, redis=self.services.redis)
            await self.event.reply(_("You have been automatically disconnected from the chat to use AI."))
            connection = await ConnectionsMiddleware.get_current_chat_info(
                self.event.chat,
                self.context.event_chat,
            )
            self.context.connection = connection
            self.context.target_chat = connection.db_model

        prompt: str = self.data["text"]
        progress_message = await ResearchProgressMessage.send(self.event)
        try:
            result = await run_research_workflow(
                prompt,
                self.connection,
                progress_callback=progress_message.update,
                services=self.services,
            )
        except AIRequestFailed as exc:
            await self.event.reply(**ai_request_failed_message(error=exc, title=_("Could not complete research")))
            return None
        header = await build_chatbot_header(
            self.connection.db_model.iid,
            redis=self.services.redis,
        )
        current_locale = self.data["i18n"].current_locale
        return await progress_message.send_final(
            build_research_doc(
                result.response,
                header=header,
                current_locale=current_locale,
            ),
        )
