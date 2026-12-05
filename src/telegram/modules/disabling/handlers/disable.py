from aiogram.dispatcher.event.handler import CallbackType
from ass_tg.types import WordArg
from beanie import PydanticObjectId
from stfu_tg import Code, Doc, Italic, KeyValue, Section, Template

from sophie_bot.db.models import DisablingModel
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.disabling.utils.get_disabled import resolve_disableable_cmd
from src.telegram.modules.help.utils.format_help import format_cmd
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.args(cmd=WordArg(l_("Command")))
@flags.handler_help(description=l_("Disables the command."))
class DisableHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("disable"), UserRestricting(admin=True)

    @staticmethod
    async def disable_cmd(chat_iid: PydanticObjectId, cmd: str) -> None:
        await DisablingModel.disable(chat_iid, cmd)

    async def handle(self):
        connection = self.connection
        cmd_name: str = self.data["cmd"].lower().removeprefix("/").removeprefix("!")

        resolved = resolve_disableable_cmd(
            cmd_name,
            self.services.modules.disableable_commands,
        )

        if not resolved:
            await self.event.reply(str(Template(_("Command {cmd} not found."), cmd=Code("/" + cmd_name))))
            return

        cmd_key, handler = resolved

        if cmd_key in await DisablingModel.get_disabled(connection.db_model.iid):
            await self.event.reply(
                str(
                    Doc(
                        Template(_("Command {cmd} is already disabled."), cmd=Code("/" + cmd_name)),
                        Italic(_("Disabled commands still work for chat administrators.")),
                    )
                )
            )
            return

        await self.disable_cmd(connection.db_model.iid, cmd_key)

        await self.event.reply(
            str(
                Section(
                    KeyValue(_("Chat"), connection.title),
                    KeyValue(_("Command"), format_cmd(handler.cmds[0])),
                    Italic(handler.description) if handler.description else None,
                    Italic(_("Disabled commands still work for chat administrators.")),
                    title=_("Command disabled"),
                )
            )
        )
