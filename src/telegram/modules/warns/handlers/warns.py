from aiogram.types import Message
from ass_tg.types import OptionalArg
from ass_tg.types.base_abc import ArgFabric

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.args.users import SophieUserArg


async def optional_user(message: Message | None, _data: dict) -> dict[str, ArgFabric]:
    if message and message.reply_to_message:
        return {}
    return {"user": OptionalArg(SophieUserArg(l_("User")))}
