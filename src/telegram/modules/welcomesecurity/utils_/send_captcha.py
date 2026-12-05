from aiogram import Bot
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)

from src.telegram.modules.welcomesecurity.utils_.emoji_captcha import EmojiCaptcha


async def send_captcha_message(
    message: Message,
    captcha: EmojiCaptcha,
    caption: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    bot: Bot,
) -> Message | bool:
    return await bot.edit_message_media(
        media=InputMediaPhoto(media=BufferedInputFile(captcha.image, "captcha.jpeg"), caption=caption),
        chat_id=message.chat.id,
        message_id=message.message_id,
        reply_markup=reply_markup,
    )
