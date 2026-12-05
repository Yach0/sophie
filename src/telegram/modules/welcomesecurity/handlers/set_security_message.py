from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from stfu_tg import Doc, Italic, Template

from sophie_bot.db.models import GreetingsModel
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.notes.utils.buttons_processor.ass_types.text_with_buttons_arg import TextWithButtonsArg
from src.telegram.modules.notes.utils.parse import parse_saveable
from src.telegram.modules.utils_.text_with_buttons import parse_text_with_buttons
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.args(text_with_buttons=TextWithButtonsArg(l_("Content")))
@flags.handler_help(description=l_("Sets welcome security message."))
class SetSecurityMessageHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("set_welcome_security"), UserRestricting(admin=True)

    async def handle(self) -> Any:
        connection = self.connection

        raw_text, text_offset, buttons = parse_text_with_buttons(self.data)

        saveable = await parse_saveable(
            self.event,
            raw_text,
            offset=text_offset,
            buttons=buttons,
            bot=self.services.bot,
        )
        await GreetingsModel.change_security_message(connection.db_model.iid, saveable)

        doc = Doc(
            Template(_("Welcome security message was saved in {chat_title}."), chat_title=Italic(connection.title)),
        )

        await self.event.reply(str(doc))


@flags.handler_help(description=l_("Deletes the welcome security message."))
class DelSecurityMessageHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("del_welcome_security"), UserRestricting(admin=True)

    async def handle(self) -> Any:
        connection = self.connection

        db_model = await GreetingsModel.get_by_chat_iid(connection.db_model.iid)
        if not db_model or not db_model.security_note:
            return await self.event.reply(
                Template(
                    _("Welcome security message in {chat_title} has not been set before"),
                    chat_title=connection.title,
                ).to_html()
            )

        db_model.security_note = None
        await db_model.save()

        doc = Doc(
            Template(
                _("Welcome security message was reset to default in {chat_title}."),
                chat_title=Italic(connection.title),
            ),
        )

        await self.event.reply(str(doc))
        return None
