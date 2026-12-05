from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from stfu_tg import Template

from sophie_bot.utils.i18n import get_i18n
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieCallbackQueryHandler, SophieMessageHandler


class SelectLangCb(CallbackData, prefix="set_lang"):
    code: str


@flags.handler_help(description=l_("Change the language of the bot in the chat."))
class LanguageHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("lang"), UserRestricting(admin=True)

    async def handle(self) -> Any:
        message: Message = self.event
        i18n = get_i18n()

        # Get the language selected for the connected chat
        chat = self.connection.db_model
        current_lang_code = (
            await self.services.locales.get_selected_locale(chat.iid) if chat else None
        ) or i18n.default_locale

        text = _("Select the language you want to use in this chat.")
        text += "\n\n"

        buttons = []
        for code in i18n.available_locales:
            locale = i18n.babels.get(code)
            display_name = i18n.locale_display(locale) if locale else code

            # Add translation stats if available
            stats = i18n.get_locale_stats(code)
            if stats and stats.percent_translated() < 100:
                display_name += f" ({stats.percent_translated()}%)"

            # Mark current language
            if code == current_lang_code:
                display_name = f"✅ {display_name}"

            buttons.append(InlineKeyboardButton(text=display_name, callback_data=SelectLangCb(code=code).pack()))

        # Organize buttons in 2 columns
        keyboard = InlineKeyboardMarkup(inline_keyboard=[buttons[i : i + 2] for i in range(0, len(buttons), 2)])

        # Add Crowdin link
        keyboard.inline_keyboard.append(
            [InlineKeyboardButton(text=_("Help us translate!"), url="https://crowdin.com/project/sophiebot")]
        )

        await message.reply(text, reply_markup=keyboard)


class LanguageCallbackHandler(SophieCallbackQueryHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return SelectLangCb.filter(), UserRestricting(admin=True)

    async def handle(self) -> Any:
        callback_data: SelectLangCb = self.callback_data

        lang_code = callback_data.code
        i18n = get_i18n()

        if lang_code not in i18n.available_locales:
            await self.event.answer(_("Language not found."), show_alert=True)
            return

        # Operate on the connected chat, so /lang in a PM configures the group it is connected to
        chat = self.connection.db_model

        # If the selected language is already active, skip the re-edit — editing the
        # message with identical content raises "message is not modified". SOPHIE-26R.
        if chat and await self.services.locales.get_selected_locale(chat.iid) == lang_code:
            await self.event.answer()
            return

        if chat:
            await self.services.locales.set_selected_locale(chat, lang_code)

        locale = i18n.babels.get(lang_code)
        display_name = i18n.locale_display(locale) if locale else lang_code

        await self.event.answer(Template(_("Language changed to {lang}"), lang=display_name).to_html())

        # Re-render the keyboard to show the new checkmark
        buttons = []
        for code in i18n.available_locales:
            babel_locale = i18n.babels.get(code)
            d_name = i18n.locale_display(babel_locale) if babel_locale else code

            stats = i18n.get_locale_stats(code)

            if stats and stats.percent_translated() < 100:
                d_name += f" ({stats.percent_translated()}%)"

            if code == lang_code:
                d_name = f"✅ {d_name}"

            buttons.append(InlineKeyboardButton(text=d_name, callback_data=SelectLangCb(code=code).pack()))

        keyboard = InlineKeyboardMarkup(inline_keyboard=[buttons[i : i + 2] for i in range(0, len(buttons), 2)])
        keyboard.inline_keyboard.append(
            [InlineKeyboardButton(text=_("Help us translate!"), url="https://crowdin.com/project/sophiebot")]
        )

        await self.edit_text(Template(_("Language set to {lang}"), lang=display_name).to_html(), reply_markup=keyboard)
