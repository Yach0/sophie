from __future__ import annotations

from typing import Any

from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.db.models.chat import ChatType
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.utils_.admin import get_admins_rights
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Reset admin rights cache; use if Sophie didn't get the recently added admin."))
class ResetAdminCache(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("admin_cache"), UserRestricting(admin=True)

    async def handle(self) -> Any:
        # TODO: Make a flag for connection middleware
        if self.connection.type == ChatType.private:
            return await self.event.reply(_("You can't use this command in private chats."))

        await get_admins_rights(self.connection.tid, bot=self.services.bot)
        await self.event.reply(_("Admin rights cache has been reset."))
        return None
