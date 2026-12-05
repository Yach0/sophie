from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.db.models.clean_notes import CleanNotesModel
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.feature_flag import FeatureFlagFilter
from src.telegram.modules.utils_.status_handler import StatusBoolHandlerABC
from src.telegram.utils import flags


@flags.handler_help(description=l_("Shows / changes the state of automatic notes cleanup."))
class CleanNotesHandlerABC(StatusBoolHandlerABC):
    header_text = l_("Automatic notes cleanup")
    change_command = "clean_notes"

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("clean_notes"), FeatureFlagFilter("cleannotes"), UserRestricting(admin=True)

    async def get_status(self) -> bool:
        chat_iid = self.connection.db_model.iid
        db_model = await CleanNotesModel.get_by_chat_iid(chat_iid)
        return db_model.enabled

    async def set_status(self, new_status: bool) -> None:
        chat_iid = self.connection.db_model.iid

        db_model = await CleanNotesModel.get_by_chat_iid(chat_iid)
        await db_model.set_status(new_status)
