from typing import Any

from aiogram import Router
from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from stfu_tg import (
    Button,
    ButtonRow,
    Buttons,
    Doc,
    Heading,
    ListItem,
    Paragraph,
    RichBlockQuote,
    Template,
    Title,
    UnorderedList,
    Url,
)

from sophie_bot.config import CONFIG
from sophie_bot.constants import AI_EMOJI
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.ai.callbacks import AIChatCallback
from src.telegram.modules.help.callbacks import (
    PMHelpModule,
    PMHelpModules,
    PMHelpStartUrlCallback,
)
from src.telegram.modules.help.utils.extract_info import get_aliased_cmds
from src.telegram.modules.help.utils.format_help import format_handler_item, group_handlers
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieCallbackQueryHandler, SophieMessageCallbackQueryHandler


@flags.handler_help(description=l_("Shows help overview for all modules."))
class PMModulesList(SophieMessageCallbackQueryHandler):
    @classmethod
    def register(cls, router: Router):
        router.message.register(cls, PMHelpStartUrlCallback.filter(), ChatTypeFilter("private"))
        router.message.register(cls, CMDFilter("help"), ChatTypeFilter("private"))
        router.callback_query.register(cls, PMHelpModules.filter())

    async def handle(self) -> Any:
        callback_data: PMHelpModules | None = self.data.get("callback_data", None)

        # Sort item by the module title
        modules = dict(
            sorted(
                self.services.modules.help_modules.items(),
                key=lambda item: str(item[1].name),
            )
        )
        # Put the featured module to the bottom; re-assigning an existing key would not move it
        if (featured_module := modules.pop(CONFIG.help_featured_module, None)) is not None:
            modules[CONFIG.help_featured_module] = featured_module

        module_buttons = [
            Button(
                f"{module.icon} {module.name}",
                callback_data=PMHelpModule(
                    module_name=module_name, back_to_start=bool(callback_data and callback_data.back_to_start)
                ).pack(),
            )
            for module_name, module in modules.items()
            if not module.exclude_public
        ]
        module_button_rows = [
            ButtonRow(*module_buttons[row_start : row_start + 2]) for row_start in range(0, len(module_buttons), 2)
        ]

        buttons = InlineKeyboardBuilder()
        if callback_data and callback_data.back_to_start:
            buttons.row(InlineKeyboardButton(text=_("⬅️ Back"), callback_data="go_to_start", style="primary"))

        buttons.row(
            InlineKeyboardButton(
                text=str(Template(_("💬{ai_emoji} Chat with Sophie for help"), ai_emoji=AI_EMOJI)),
                callback_data=AIChatCallback().pack(),
                style="primary",
            )
        )

        doc = Doc(
            Heading(_("Help")),
            Paragraph(_("There are three ways to find your way around Sophie:")),
            UnorderedList(
                ListItem(Url(_("📖 The wiki"), CONFIG.wiki_link) + " — " + _("detailed information on every feature")),
                ListItem(_("🧩 The modules below — a quick overview of the commands in each one")),
                ListItem(_("💬 Sophie herself — ask her how to use her, in your own words")),
            ),
            Title(_("Select a module to get help with"), level=5),
            Buttons(*module_button_rows) if module_button_rows else None,
        )

        await self.answer_rich(doc, reply_markup=buttons.as_markup())


class PMModuleHelp(SophieCallbackQueryHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (PMHelpModule.filter(),)

    async def handle(self) -> Any:
        callback_data: PMHelpModule = self.data["callback_data"]
        module_name = callback_data.module_name
        help_modules = self.services.modules.help_modules
        module = help_modules.get(module_name)

        if not module:
            await self.event.answer(_("Module not found"))
            return

        cmds = list(filter(lambda x: not x.only_op, module.handlers))

        doc = Doc(Heading(f"{module.icon} {module.name}"))
        if module.description:
            doc += RichBlockQuote(module.description)
        if module.info:
            doc += Paragraph(module.info)

        for section_title, handlers in group_handlers(cmds):
            doc += Heading(section_title, level=2)
            doc += UnorderedList(*(ListItem(format_handler_item(handler)) for handler in handlers))

        for a_mod_name, a_cmds in get_aliased_cmds(help_modules, module_name).items():
            a_module = help_modules[a_mod_name]
            doc += Heading(
                Template(_("Aliased commands from {module}"), module=f"{a_module.icon} {a_module.name}"), level=2
            )
            doc += UnorderedList(*(ListItem(format_handler_item(handler)) for handler in a_cmds))

        buttons = InlineKeyboardBuilder()

        if module.advertise_wiki_page:
            doc += Buttons(
                ButtonRow(Button(_("📖 Wiki page with more info"), url=CONFIG.wiki_modules_link + module_name))
            )
        buttons.row(
            InlineKeyboardButton(
                text=_("⬅️ Back"),
                callback_data=PMHelpModules(back_to_start=callback_data.back_to_start).pack(),
                style="primary",
            )
        )

        await self.answer_rich(doc, reply_markup=buttons.as_markup())
