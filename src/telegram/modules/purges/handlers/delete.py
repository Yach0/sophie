from datetime import UTC, datetime, timedelta
from typing import Any

from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Deletes the replied message."))
class DelMsgCmdHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter(("delete", "del")),
            UserRestricting(admin=True, can_delete_messages=True),
            BotHasPermissions(can_delete_messages=True),
            ~ChatTypeFilter("private"),
        )

    async def handle(self) -> Any:
        if not self.event.from_user:
            return None

        reply_to_message = self.event.reply_to_message
        if not reply_to_message:
            return await self.event.reply(_("Reply to a message to delete it."))

        if reply_to_message.date <= (datetime.now(tz=UTC) - timedelta(days=2)):
            return await self.event.reply(
                _(
                    "Couldn't delete the message older than 48 hours (2 days). "
                    "You can delete it nevertheless using Telegram's admin tools."
                )
            )

        await common_try(
            self.services.bot.delete_messages(self.event.chat.id, [self.event.message_id, reply_to_message.message_id])
        )

        await log_event(
            self.event.chat.id,
            self.event.from_user.id,
            LogEvent.MESSAGE_DELETED,
            {"message_id": reply_to_message.message_id},
        )
        return None
