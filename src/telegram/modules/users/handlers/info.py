from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from ass_tg.types import OptionalArg
from stfu_tg import Doc, KeyValue, Section, Template, Title, UserLink

from sophie_bot.db.models import ChatModel
from sophie_bot.db.models.chat import UserInGroupModel
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.args.users import SophieUserArg
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.antispam.service import build_user_antispam_section
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.modules.utils_.message import is_real_reply
from src.telegram.modules.utils_.reply_or_answer import reply_or_answer
from src.telegram.utils import flags
from src.telegram.utils.federation_ban_check import get_user_federation_ban_info
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Shows the additional information about the user."))
@flags.disableable(name="info")
@flags.args(user=OptionalArg(SophieUserArg(l_("User"), allow_unknown_id=True)))
class UserInfoHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (CMDFilter("info"),)

    async def handle(self) -> Any:
        # Fallback to replied user or self if no user argument was provided
        target_user: ChatModel | None = self.data.get("user")
        if not target_user:
            reply = self.event.reply_to_message if is_real_reply(self.event) else None
            if reply is not None and reply.from_user is not None and reply.sender_chat is None:
                target_user = await ChatModel.upsert_user(reply.from_user)
            else:
                user = getattr(self.event, "from_user", None)
                if user:
                    target_user = await ChatModel.upsert_user(user)

        if not target_user:
            await reply_or_answer(self.event, _("Could not identify user."))
            return

        chat_tid = self.connection.tid
        user_tid = target_user.tid

        doc = Doc(Title(_("User Information")))

        doc += KeyValue(_("ID"), target_user.tid)
        doc += KeyValue(_("First Name"), target_user.first_name_or_title)

        if target_user.last_name:
            doc += KeyValue(_("Last Name"), target_user.last_name)

        if target_user.username:
            doc += KeyValue(_("Username"), f"@{target_user.username}")

        doc += KeyValue(
            _("User Link"),
            UserLink(user_id=target_user.tid, name=target_user.first_name_or_title),
        )

        doc += Section()

        if await is_user_admin(chat_tid, user_tid):
            doc += KeyValue(_("Notice"), _("This user is an admin in this chat."))

        federation_ban_info = await get_user_federation_ban_info(self.connection.db_model.iid, user_tid)
        if federation_ban_info and federation_ban_info.scope == "current":
            doc += KeyValue(
                _("Notice"),
                Template(
                    _("The user is banned in the current federation: {fed_name} ({fed_id})."),
                    fed_name=federation_ban_info.fed_name,
                    fed_id=federation_ban_info.fed_id,
                ),
            )
        elif federation_ban_info and federation_ban_info.scope == "subscribed":
            doc += KeyValue(
                _("Notice"),
                Template(
                    _("The user is banned in a subscribed federation: {fed_name} ({fed_id})."),
                    fed_name=federation_ban_info.fed_name,
                    fed_id=federation_ban_info.fed_id,
                ),
            )

        # Count shared groups
        # We search for UserInGroupModel entries where the user is the target user
        shared_chats_count = await UserInGroupModel.find(UserInGroupModel.user.id == target_user.iid).count()

        doc += KeyValue(_("Shared Chats"), shared_chats_count)

        antispam_section = await build_user_antispam_section(user_tid, chat_tid, self.services)
        if antispam_section is not None:
            doc += antispam_section

        await reply_or_answer(self.event, doc)
