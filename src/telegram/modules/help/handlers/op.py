from aiogram.dispatcher.event.handler import CallbackType
from stfu_tg import Section

from sophie_bot.constants import TELEGRAM_MESSAGE_LENGTH_LIMIT
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.user_status import IsOP
from src.telegram.modules.help.utils.extract_info import HandlerHelp, ModuleHelp
from src.telegram.modules.help.utils.format_help import format_handlers
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler

OP_COMMANDS_MESSAGE_LENGTH_LIMIT = TELEGRAM_MESSAGE_LENGTH_LIMIT - 100


def _format_module_commands(module: ModuleHelp, handlers: list[HandlerHelp] | None = None) -> str:
    return str(Section(format_handlers(handlers or module.handlers), title=f"{module.name} {module.icon}"))


def _format_module_commands_chunks(module: ModuleHelp) -> list[str]:
    module_text = _format_module_commands(module)
    if len(module_text) <= OP_COMMANDS_MESSAGE_LENGTH_LIMIT:
        return [module_text]

    return [_format_module_commands(module, [handler]) for handler in module.handlers]


def format_op_commands_messages(modules: list[ModuleHelp]) -> list[str]:
    messages: list[str] = []
    current_message_parts: list[str] = []
    current_message_length = 0

    for module in modules:
        for module_text in _format_module_commands_chunks(module):
            separator_length = 2 if current_message_parts else 0
            next_message_length = current_message_length + separator_length + len(module_text)

            if current_message_parts and next_message_length > OP_COMMANDS_MESSAGE_LENGTH_LIMIT:
                messages.append("\n\n".join(current_message_parts))
                current_message_parts = [module_text]
                current_message_length = len(module_text)
                continue

            current_message_parts.append(module_text)
            current_message_length = next_message_length

    if current_message_parts:
        messages.append("\n\n".join(current_message_parts))

    return messages


@flags.handler_help(description=l_("Lists all module commands, including operator-only commands."))
class OpCMDSList(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("op_cmds"), IsOP(True)

    async def handle(self) -> None:
        for text in format_op_commands_messages(list(self.services.modules.help_modules.values())):
            await self.event.reply(text)
