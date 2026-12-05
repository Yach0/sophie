from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from stfu_tg import Section

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.help.utils.extract_info import HandlerHelp
from src.telegram.modules.help.utils.format_help import format_handlers
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Lists all commands that can be disabled."))
@flags.disableable(name="disableable")
class ListDisableable(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (CMDFilter("disableable"),)

    def get_disable_able_commands(self) -> list[HandlerHelp]:
        return list(self.services.modules.disableable_commands.values())

    async def handle(self) -> Any:
        await self.event.reply(
            str(
                Section(
                    format_handlers(
                        self.get_disable_able_commands(), show_only_in_groups=False, show_disable_able=False
                    ),
                    title=_("Disable-able commands"),
                )
            )
        )
