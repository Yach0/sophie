from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, Message, User

from sophie_bot.db.models import RulesModel
from sophie_bot.db.models.notes import Saveable
from sophie_bot.utils.i18n import gettext as _
from src.telegram.modules.greetings.default_welcome import get_default_welcome_message
from src.telegram.modules.notes.utils.send import send_saveable


async def send_welcome(
    message: Message,
    saveable: Saveable | None,
    cleanservice_enabled: bool,
    chat_rules: RulesModel | None,
    user: User | None = None,
    send_to_chat_id: int | None = None,
    additional_keyboard: InlineKeyboardMarkup | None = None,
    receiver_user_id: int | None = None,
    owner_chat_tid: int | None = None,
    *,
    bot: Bot,
    collect_sent: list[Message] | None = None,
) -> Message | None:
    chat_id = send_to_chat_id or message.chat.id

    rules_text = chat_rules.text or "" if chat_rules else _("No chat rules, have fun!")
    additional_fillings = {"rules": rules_text}

    saveable = saveable or get_default_welcome_message(bool(chat_rules))

    return await send_saveable(
        message,
        chat_id,
        saveable,
        reply_to=message.message_id if not cleanservice_enabled and send_to_chat_id is None else None,
        additional_fillings=additional_fillings,
        additional_keyboard=additional_keyboard,
        user=user,
        message_thread_id=message.message_thread_id if send_to_chat_id is None else None,
        receiver_user_id=receiver_user_id,
        owner_chat_tid=owner_chat_tid or message.chat.id,
        bot=bot,
        collect_sent=collect_sent,
    )
