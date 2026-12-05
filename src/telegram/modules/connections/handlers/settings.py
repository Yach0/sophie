from __future__ import annotations

from abc import ABC

from sophie_bot.db.models.chat_connection_settings import ChatConnectionSettingsModel
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules.utils_.status_handler import StatusBoolHandlerABC
from src.telegram.utils import flags


@flags.handler_help(description=l_("Sets whether normal users (non-admins) are allowed to connect."))
class AllowUsersConnectCmd(StatusBoolHandlerABC, ABC):
    header_text = l_("Allow users to connect")
    change_command = "allow_users_connect"

    @staticmethod
    def filters():
        from src.telegram.filters.admin_rights import UserRestricting
        from src.telegram.filters.chat_status import ChatTypeFilter
        from src.telegram.filters.cmd import CMDFilter

        return (
            CMDFilter("allow_users_connect"),
            ChatTypeFilter("group", "supergroup"),
            UserRestricting(admin=True),
        )

    async def get_status(self) -> bool:
        settings = await ChatConnectionSettingsModel.get_by_chat_iid(self.connection.db_model.iid)
        return settings.allow_users_connect if settings else False

    async def set_status(self, new_status: bool):
        chat_iid = self.connection.db_model.iid
        settings = await ChatConnectionSettingsModel.get_by_chat_iid(chat_iid)
        if not settings:
            settings = ChatConnectionSettingsModel(chat=chat_iid, allow_users_connect=new_status)
            await settings.insert()
        else:
            settings.allow_users_connect = new_status
            await settings.save()
