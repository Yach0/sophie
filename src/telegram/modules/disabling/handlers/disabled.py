from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from stfu_tg import Section

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.disabling.utils.get_disabled import get_disabled_handlers
from src.telegram.modules.help.utils.format_help import format_handlers
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Lists all disabled commands."))
@flags.disableable(name="disabled")
class ListDisabled(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("disabled"), UserRestricting(admin=True)

    async def handle(self) -> Any:
        disabled = await get_disabled_handlers(
            self.connection.db_model.iid,
            self.services.modules.disableable_commands,
        )

        if not disabled:
            await self.event.reply(_("No disabled commands found."))
            return

        await self.event.reply(str(Section(format_handlers(disabled), title=_("Disabled commands"))))
