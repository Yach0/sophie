from datetime import UTC, datetime
from typing import Any

from aiogram import Router
from aiogram.types import BufferedInputFile, Message
from beanie import PydanticObjectId
from ujson import dumps

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.middlewares.connections import ChatConnection
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieBaseHandler

VERSION = 6


def text_to_buffered_file(text: str, filename: str = "data.txt") -> BufferedInputFile:
    return BufferedInputFile(text.encode(), filename=filename)


@flags.handler_help(description=l_("Exports your data to a JSON file."))
class TriggerExport(SophieBaseHandler[Message]):
    @classmethod
    def register(cls, router: Router) -> None:
        router.message.register(cls, CMDFilter("export"), ChatTypeFilter("private"), UserRestricting(admin=True))

    async def get_data(self, chat_iid: PydanticObjectId) -> list[dict[str, Any]]:
        return [
            exported
            for export_data in self.services.modules.export_hooks
            if (
                exported := await export_data(
                    chat_iid,
                    self.services,
                )
            )
        ]

    async def handle(self) -> Any:
        connection: ChatConnection = self.connection

        await self.event.reply(_("Export is started, this may take a while."))

        data = self.get_initial_data(connection)
        modules_data = await self.get_data(connection.db_model.iid)

        for module_data in modules_data:
            data.update(module_data)

        jfile = text_to_buffered_file(dumps(data, indent=2))
        text = _("Export is done.")
        await self.event.reply_document(jfile, caption=text)

    @staticmethod
    def get_initial_data(connection: ChatConnection) -> dict[str, Any]:
        return {
            "general": {
                "chat_name": connection.title,
                "chat_id": connection.tid,
                "date": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"),
                "version": VERSION,
            }
        }
