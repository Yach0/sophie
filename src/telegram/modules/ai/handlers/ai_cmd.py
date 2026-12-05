from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from ass_tg.types import OptionalArg, TextArg

from sophie_bot.utils.ai_features import AI_FEATURE_CHATBOT
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.middlewares.connections import ConnectionsMiddleware
from src.telegram.modules.ai.filters.ai_mode import AICapabilityFilter
from src.telegram.modules.ai.filters.quota import AIQuotaFilter
from src.telegram.modules.ai.utils.ai_chatbot_reply import ai_chatbot_reply
from src.telegram.modules.ai.utils.support_replies import suppress_support_reply
from src.telegram.modules.connections.utils.connection import set_connected_chat
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.args(
    text=OptionalArg(TextArg(l_("Prompt"))),
)
@flags.handler_help(description=l_("Ask Sophie a question."))
@flags.status(value="typing")
@flags.ai_chatbot_response()
@flags.ai_cache(cache_handler_result=True)
@flags.disableable(name="ai")
class AiCmd(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("ai", allow_caption=True),
            AICapabilityFilter(lambda capabilities: capabilities.chatbot_for_users, admins_bypass=True),
            AIQuotaFilter(AI_FEATURE_CHATBOT),
        )

    async def handle(self) -> Any:
        self.data["ai_message_handled"] = True
        user_text: str | None = self.data["text"]
        if self.data.get("ai_support_proactive") and self.event.reply_to_message:
            await suppress_support_reply(
                self.event.reply_to_message, bot_id=self.services.bot.id, redis=self.services.redis
            )

        if self.event.chat.type == "private" and self.connection.is_connected and self.event.from_user:
            await set_connected_chat(self.event.from_user.id, None, redis=self.services.redis)
            await self.event.reply(_("You have been automatically disconnected from the chat to use AI."))
            connection = await ConnectionsMiddleware.get_current_chat_info(
                self.event.chat,
                self.context.event_chat,
            )
            self.context.connection = connection
            self.context.target_chat = connection.db_model

        return await ai_chatbot_reply(
            self.event,
            self.connection,
            user_text,
            mode=self.data["ai_mode"],
            services=self.services,
        )
