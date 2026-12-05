from asyncio import sleep
from datetime import UTC, datetime, timedelta
from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.exceptions import TelegramBadRequest

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.shared.utils.logger import log
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.metrics.moderation import track_purge
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.modules.utils_.telegram_exceptions import MSG_TO_DEL_NOT_FOUND
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Purges all messages after the replied message (including the replied message)."))
class PurgeMessagesHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("purge"),
            UserRestricting(admin=True, can_delete_messages=True),
            BotHasPermissions(can_delete_messages=True),
            ~ChatTypeFilter("private"),
        )

    async def handle(self) -> Any:
        if not self.event.from_user:
            return None

        reply_to_message = self.event.reply_to_message
        if not reply_to_message:
            return await self.event.reply(_("Reply to a message to start."))

        if reply_to_message.date <= datetime.now(tz=UTC) - timedelta(days=2):
            return await self.event.reply(
                _(
                    "Couldn't delete the messages older than 48 hours (2 days). "
                    "You can delete them nevertheless using Telegram's admin tools."
                )
            )

        first = reply_to_message.message_id
        last = self.event.message_id

        chat_id = self.event.chat.id

        messages: list[int] = []
        for message_id in range(first, last + 1):
            messages.append(message_id)

            if len(messages) == 100:
                await common_try(self.services.bot.delete_messages(chat_id, messages))
                messages = []

        await common_try(self.services.bot.delete_messages(chat_id, messages))

        count = last - first + 1
        track_purge(count)
        await log_event(
            chat_id,
            self.event.from_user.id,
            LogEvent.MESSAGES_PURGED,
            {"count_approx": count},
        )

        msg = await self.services.bot.send_message(
            chat_id, _("Purge completed. This message will be removed in 5 seconds.")
        )
        await sleep(5)
        try:
            await msg.delete()
        except TelegramBadRequest as error:
            if error.message.removeprefix("Bad Request: ") != MSG_TO_DEL_NOT_FOUND:
                raise
            log.info("Purge completion message already deleted", chat_tid=chat_id, message_id=msg.message_id)
        return None
