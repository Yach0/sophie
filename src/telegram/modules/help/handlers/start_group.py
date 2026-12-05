from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, LinkPreviewOptions
from aiogram.utils.keyboard import InlineKeyboardBuilder
from stfu_tg import Doc, Template, Url

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.shared.config import CONFIG
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.message_status import NoArgs
from src.telegram.modules.help.callbacks import PMHelpStartUrlCallback
from src.telegram.modules.utils_.reply_or_answer import reply_or_answer
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Shows the start message."))
@flags.disableable(name="start")
class StartGroupHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("start"), ~ChatTypeFilter("private"), NoArgs(True)

    async def handle(self) -> Any:
        state: FSMContext = self.state

        # Reset current state
        await state.clear()

        buttons = InlineKeyboardBuilder()
        buttons.add(InlineKeyboardButton(text=f"ℹ️ {_('Help')}", url=PMHelpStartUrlCallback().pack()))

        text = Doc(
            _("My name is Sophie; I help manage this group in an efficient way!"),
            Template(
                _("Join the {chat} and {channel}."),
                chat=Url(_("💬 Support Chat"), CONFIG.support_link),
                channel=Url(_("📢 NEWS Channel"), CONFIG.news_channel),
            ),
        )

        await reply_or_answer(
            self.event,
            text.to_html(),
            reply_markup=buttons.as_markup(),
            link_preview_options=LinkPreviewOptions(is_disabled=True),
        )
