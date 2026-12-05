from __future__ import annotations

from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from ass_tg.types import OptionalArg, TextArg
from ass_tg.types.base_abc import ArgFabric
from stfu_tg import KeyValue, Section, UserLink

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.exception import SophieException
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.shared.config import CONFIG
from src.shared.utils.logger import log
from src.telegram.args.users import SophieUserArg
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.utils_.admin import get_admin_record, get_admins_rights
from src.telegram.modules.utils_.get_user import get_arg_or_reply_user, get_union_user
from src.telegram.modules.utils_.message import is_real_reply
from src.telegram.modules.utils_.reply_or_answer import reply_or_answer
from src.telegram.modules.utils_.telegram_exceptions import (
    CHAT_ADMIN_REQUIRED,
    NOT_ENOUGH_RIGHTS,
    RIGHT_FORBIDDEN,
    USER_NOT_ADMIN,
)
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler

PROMOTE_PERMISSIONS = (
    "can_invite_users",
    "can_change_info",
    "can_restrict_members",
    "can_delete_messages",
    "can_pin_messages",
    "can_delete_stories",
)


def tolerated_title_errors(granted_permissions: dict[str, bool]) -> tuple[str, ...]:
    """Errors from set_chat_administrator_custom_title that must not fail the command.

    USER_NOT_ADMIN means the promotion did not take effect. That is a benign race only when rights
    were actually granted -- Telegram has not committed them yet, so only the title is lost. When no
    rights were granted the promotion is a no-op and the failure is real, so it must surface rather
    than let the handler report a successful promotion.
    """
    tolerated = (RIGHT_FORBIDDEN, NOT_ENOUGH_RIGHTS)
    if any(granted_permissions.values()):
        return *tolerated, USER_NOT_ADMIN
    return tolerated


@flags.handler_help(description=l_("Promotes the user to admins."))
class PromoteUserHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("promote"),
            UserRestricting(can_promote_members=True),
            BotHasPermissions(can_promote_members=True),
        )

    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict[str, ArgFabric]:
        args: dict[str, ArgFabric] = {}

        if not message or not is_real_reply(message):
            args["user"] = SophieUserArg(l_("User"))

        args["admin_title"] = OptionalArg(TextArg(l_("?Admin title")))

        return args

    async def handle(self) -> Any:
        connection = self.connection

        admin_title: str | None = self.data.get("admin_title")

        if not self.event.from_user:
            raise SophieException("No from_user")

        user = get_union_user(get_arg_or_reply_user(self.event, self.data))

        if user.chat_id == CONFIG.bot_id:
            return await self.event.reply(_("I cannot promote myself."))

        if self.event.from_user and user.chat_id == self.event.from_user.id:
            return await self.event.reply(_("You cannot promote yourself."))

        if admin_title and len(admin_title) > 16:
            return await self.event.reply(_("Admin title is too long."))

        # Determine which permissions the invoking admin is allowed to grant.
        # Operators and chat creators may grant the full set; regular admins
        # can only delegate permissions they themselves hold.
        invoker_id = self.event.from_user.id
        grant_all = invoker_id in CONFIG.operators

        admin_record = None
        user_model = None
        chat_model = None
        if not grant_all:
            user_model = await ChatModel.get_by_tid(invoker_id)
            chat_model = connection.db_model
            if user_model and chat_model:
                admin_record = await get_admin_record(chat_model, user_model)
                if admin_record and admin_record.member.status == ChatMemberStatus.CREATOR:
                    grant_all = True

        if grant_all:
            granted_permissions = {perm: True for perm in PROMOTE_PERMISSIONS}
        else:
            granted_permissions = {}
            if user_model and chat_model and admin_record:
                for perm in PROMOTE_PERMISSIONS:
                    granted_permissions[perm] = bool(getattr(admin_record.member, perm, False))
            else:
                # Fallback: cannot determine permissions, grant nothing extra
                granted_permissions = {perm: False for perm in PROMOTE_PERMISSIONS}

        try:
            await self.services.bot.promote_chat_member(
                chat_id=connection.tid,
                user_id=user.chat_id,
                **granted_permissions,
            )
        except TelegramBadRequest as err:
            if any(reason in err.message for reason in (CHAT_ADMIN_REQUIRED, RIGHT_FORBIDDEN)):
                log.info("PromoteUser: Bot cannot promote member", error=str(err))
                return await self.event.reply(
                    _("I cannot promote this user because I no longer have the required administrator rights.")
                )
            raise

        if admin_title:
            try:
                await self.services.bot.set_chat_administrator_custom_title(
                    chat_id=connection.tid, user_id=user.chat_id, custom_title=admin_title
                )
            except TelegramBadRequest as err:
                if any(known in err.message for known in tolerated_title_errors(granted_permissions)):
                    log.debug("PromoteUser: Can't set admin title, ignoring", error=str(err))
                else:
                    raise

        # Reset admin cache
        await get_admins_rights(connection.tid, bot=self.services.bot)

        doc = Section(
            KeyValue(_("Chat"), connection.title),
            KeyValue(_("User"), UserLink(user.chat_id, user.first_name)),
            KeyValue(_("Promoted by"), UserLink(self.event.from_user.id, self.event.from_user.first_name)),
            KeyValue(_("Admin title"), admin_title) if admin_title else _("No admin title"),
            title=_("Admin promoted successfully"),
        )

        await reply_or_answer(self.event, doc)
        return None
