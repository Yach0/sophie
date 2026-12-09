from __future__ import annotations

from aiogram import F, Router
from aiogram.dispatcher.event.handler import CallbackType
from beanie.odm.fields import Link as BeanieLink
from stfu_tg import Code, Doc, HList, InvisibleSymbol, KeyValue, Template, UserLink

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.feature_flag import FeatureFlagFilter
from src.telegram.modules.utils_.admin import get_chat_admins, is_user_admin
from src.telegram.modules.utils_.reply_or_answer import reply_or_answer
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler

from ..callbacks import report_action_keyboard


@flags.handler_help(description=l_("Reports the replied message."))
@flags.disableable(name="report")
class ReportHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return ()

    @classmethod
    def register(cls, router: Router) -> None:
        router.message.register(cls, CMDFilter(("report",)), F.chat.type.in_({"group", "supergroup"}))
        router.message.register(cls, F.text.regexp(r"^@admin(s)?$"), F.chat.type.in_({"group", "supergroup"}))

    async def handle(self) -> None:
        message = self.event
        if not message.from_user:
            return

        user_id = message.from_user.id
        chat_id = message.chat.id

        # Check if user is admin
        if await is_user_admin(chat_id, user_id):
            await message.reply(_("You are an admin; you don't need to report."))
            return

        reported_message = message.reply_to_message
        if not reported_message or not reported_message.from_user:
            await message.reply(_("You need to reply to a message to report it."))
            return

        offender_id = reported_message.from_user.id
        if await is_user_admin(chat_id, offender_id):
            await message.reply(_("You cannot report an admin."))
            return

        # Get admins
        chat = await ChatModel.get_by_tid(chat_id)
        if not chat:
            return

        admins = await get_chat_admins(chat, fetch_links=True)

        # Build message
        offender_mention = UserLink(offender_id, reported_message.from_user.full_name)

        doc = Doc()

        # Mention admins
        mentions = []
        for admin in admins:
            if not admin.user:
                continue
            user = admin.user
            if isinstance(user, BeanieLink):
                user = await user.fetch()
            if isinstance(user, BeanieLink):
                continue
            if hasattr(user, "tid"):
                mentions.append(UserLink(user.tid, InvisibleSymbol()))

        # Mentions are placed here; adding them to the final line
        # widens the Telegram message bubble.
        doc += HList(
            Template(_("User {user} ({user_id}) has been reported!"), user=offender_mention, user_id=Code(offender_id)),
            *mentions,
            divider="",
        )

        doc += KeyValue(_("Reported by"), UserLink(message.from_user.id, message.from_user.full_name))

        # Add reason if present
        # message.text is guaranteed to exist by CMDFilter usually, but good to check
        if message.text:
            command_args = message.text.split(maxsplit=1)
            if len(command_args) > 1:
                doc += KeyValue(_("Reason"), command_args[1])

        if not reported_message.sender_chat and await FeatureFlagFilter("report_moderation")(
            message, self.services, self.context
        ):
            markup = report_action_keyboard(offender_id, can_mute=message.chat.type == "supergroup")
            await reply_or_answer(reported_message, doc, reply_markup=markup)
        else:
            await message.reply(str(doc))
