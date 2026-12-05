from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from ass_tg.types import BooleanArg
from ass_tg.types.base_abc import ArgFabric
from stfu_tg import Bold, Doc, Italic, KeyValue, Section, Template

from sophie_bot.db.models import PrivateNotesModel
from sophie_bot.utils.exception import SophieException
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.message_status import HasArgs
from src.telegram.middlewares.connections import ChatConnection
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Show current state of Private Notes."))
class PMNotesStatus(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter(("pm_notes", "private_notes")), ~ChatTypeFilter("private")

    async def handle(self) -> Any:
        connection: ChatConnection = self.connection

        if not connection.db_model:
            raise SophieException("Chat has no database model saved.")

        state = await PrivateNotesModel.get_state(connection.db_model.iid)

        doc = Doc(
            Section(
                KeyValue(_("Chat"), connection.title),
                KeyValue(_("Current state"), _("Enabled") if state else _("Disabled")),
                title=_("Private Notes"),
            ),
            Template(_("Use '{cmd}' to change it."), cmd=Italic("/pm_notes (on / off)")),
        )

        await self.event.reply(str(doc), disable_web_page_preview=True)


@flags.args(new_state=BooleanArg(l_("New state")))
@flags.handler_help(description=l_("Control Private Notes."))
class PMNotesControl(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter(("pm_notes", "private_notes")),
            ~ChatTypeFilter("private"),
            HasArgs(True),
            UserRestricting(admin=True),
        )

    @classmethod
    async def handler_args(cls, message: Any | None, data: dict[str, Any]) -> dict[str, ArgFabric]:
        return {"new_state": BooleanArg(l_("New state"))}

    async def handle(self) -> Any:
        new_state: bool = self.data["new_state"]
        connection: ChatConnection = self.connection

        if not connection.db_model:
            raise SophieException("Chat has no database model saved.")

        await PrivateNotesModel.set_state(connection.db_model.iid, new_state)

        status_text = _("enabled") if new_state else _("disabled")

        doc = Doc(
            Bold(
                Template(
                    _("PrivateNotes have been {status} in {chat}."), status=status_text.lower(), chat=connection.title
                )
            )
        )

        await self.event.reply(str(doc), disable_web_page_preview=True)
