from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.db.models.greetings import GreetingsModel
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.utils_.status_handler import StatusBoolHandlerABC
from src.telegram.utils import flags


@flags.handler_help(description=l_("Shows / changes the state of automatic welcome messages cleanup."))
class CleanWelcomeHandlerABC(StatusBoolHandlerABC):
    header_text = l_("Automatic welcome messages cleanup")
    change_command = "clean_welcome"

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("clean_welcome"), UserRestricting(admin=True)

    async def get_status(self) -> bool:
        chat_iid = self.connection.db_model.iid
        db_model = await GreetingsModel.get_by_chat_iid(chat_iid)
        return bool((db_model.clean_welcome and db_model.clean_welcome.enabled) if db_model else False)

    async def set_status(self, new_status: bool):
        chat_iid = self.connection.db_model.iid

        db_model = await GreetingsModel.get_by_chat_iid(chat_iid)
        await db_model.set_clean_welcome_status(new_status)
