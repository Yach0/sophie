from aiogram import F
from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import Message
from stfu_tg import Doc, KeyValue, Template, Title, UserLink

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.i18n import gettext as _
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.feature_flag import FeatureFlagFilter
from src.telegram.metrics.moderation import track_moderation_action
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event
from src.telegram.modules.restrictions.utils.logging import add_offending_message_text
from src.telegram.modules.restrictions.utils.restrictions import execute_restriction
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.modules.utils_.reply_or_answer import reply_or_answer
from src.telegram.modules.warns.utils import warn_user
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils.handlers import SophieCallbackQueryHandler

from ..callbacks import ReportAction, ReportActionCallback

_REPORT_CLAIM_SECONDS = 86400


class ReportActionHandler(SophieCallbackQueryHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            ReportActionCallback.filter(),
            F.message.chat.type.in_({"group", "supergroup"}),
            FeatureFlagFilter("report_moderation", notify_callback=True),
            UserRestricting(can_restrict_members=True),
            BotHasPermissions(can_restrict_members=True),
        )

    async def handle(self) -> None:
        callback = self.event
        message = callback.message
        if not isinstance(message, Message):
            await callback.answer(_("The message is inaccessible. Please write the command again"), show_alert=True)
            return

        markup = message.reply_markup
        if not markup or not any(
            button.callback_data == callback.data for row in markup.inline_keyboard for button in row
        ):
            await callback.answer(_("This report has already been handled."), show_alert=True)
            return

        action_data: ReportActionCallback = self.data["callback_data"]
        chat = self.connection.db_model
        admin = self.context.actor
        target = await ChatModel.get_by_tid(action_data.user_tid)
        if target is None or admin is None:
            await callback.answer(_("User not found in database."), show_alert=True)
            return
        if target.tid in {self.bot.id, admin.tid} or await is_user_admin(chat, target):
            await callback.answer(_("I cannot take moderation action against this user."), show_alert=True)
            return

        # A second callback can still carry the old keyboard while the first action is running.
        redis = self.services.redis
        claim_key = f"report:action:{chat.tid}:{message.message_id}"
        if not await redis.set(claim_key, "1", nx=True, ex=_REPORT_CLAIM_SECONDS):
            await callback.answer(_("This report has already been claimed."), show_alert=True)
            return

        reported_message = message.reply_to_message
        reason = _("Reported message")
        result_details = Doc()
        if action_data.action is ReportAction.WARN:
            current, limit, punishment, _warn = await warn_user(
                chat,
                target,
                admin,
                reason,
                trigger_message=reported_message,
                action_context=self.data,
                services=self.services,
            )
            event = LogEvent.WARN_ADDED
            title = _("⚠️ User warned")
            details = {"target_user_id": target.tid, "reason": reason, "current": current, "limit": limit}
            result_details += KeyValue(_("Warnings count"), f"{current}/{limit}")
            if punishment:
                result_details += Template(
                    _("User has been {punishment} due to reaching max warns."), punishment=punishment
                )
        else:
            if action_data.action is ReportAction.MUTE:
                restriction, event, title = RestrictionAction.MUTE, LogEvent.USER_MUTED, _("User muted")
            else:
                restriction, event, title = RestrictionAction.BAN, LogEvent.USER_BANNED, _("User banned")
            result = await execute_restriction(self.services.bot, restriction, chat.tid, target.tid)
            if not result.applied:
                await redis.delete(claim_key)
                await callback.answer(_("Could not apply the moderation action. Please try again."), show_alert=True)
                return

            track_moderation_action(action_data.action.value, chat_type=message.chat.type)
            details = {"target_user_id": target.tid, "reason": reason}

        await log_event(chat.tid, admin.tid, event, add_offending_message_text(details, reported_message))
        await common_try(message.edit_reply_markup(reply_markup=None))
        await reply_or_answer(
            message,
            Doc(
                Title(title),
                KeyValue(_("User"), UserLink(target.tid, target.first_name_or_title)),
                KeyValue(_("By admin"), UserLink(admin.tid, admin.first_name_or_title)),
                result_details,
            ),
        )
        await callback.answer(title)
