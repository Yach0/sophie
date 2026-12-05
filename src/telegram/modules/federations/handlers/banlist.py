from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from stfu_tg import Doc, KeyValue, Title

from sophie_bot.constants import MAX_BANLIST_EXPORT_SIZE
from sophie_bot.db.models import Federation
from sophie_bot.db.models.federations import FederationTask
from sophie_bot.db.models.federations_enums import FederationTaskType, TaskStatus
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.federations.handlers.base import FederationCommandHandler
from src.telegram.modules.federations.services import FederationBanService
from src.telegram.modules.federations.services.permissions import FederationPermissionService
from src.telegram.modules.utils_.acting_user import require_acting_user
from src.telegram.utils import flags


@flags.handler_help(description=l_("Show list of banned users in federation."))
class FederationBanListHandler(FederationCommandHandler):
    """Handler for showing federation ban lists."""

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (CMDFilter(("fban_list", "export_fbans", "fexport")),)

    async def handle_federation_command(self, federation: Federation) -> Any:
        """Create export task for federation ban list."""
        if not self.event.from_user:
            await self.event.reply(_("This command can only be used by users."))
            return

        user_db = await require_acting_user(self.event, self.context)
        if not user_db:
            return

        user_iid = user_db.iid
        user_tid = self.event.from_user.id

        if not await FederationPermissionService.can_ban_in_federation(federation, user_tid):
            await self.event.reply(_("You don't have permission to view ban lists in this federation."))
            return

        ban_count = await FederationBanService.get_federation_ban_count(federation.fed_id, redis=self.services.redis)

        if ban_count == 0:
            await self.event.reply(
                Doc(
                    Title(_("🏛 Federation Ban List")),
                    KeyValue(_("Federation"), federation.fed_name),
                    _("This federation has no banned users."),
                ).to_html()
            )
            return

        if ban_count > MAX_BANLIST_EXPORT_SIZE:
            await self.event.reply(
                Doc(
                    Title(_("❌ Export Too Large")),
                    KeyValue(_("Federation"), federation.fed_name),
                    KeyValue(_("Total bans"), ban_count),
                    KeyValue(_("Maximum export size"), MAX_BANLIST_EXPORT_SIZE),
                    _("This federation has too many bans to export. Please contact bot owner for assistance."),
                ).to_html()
            )
            return

        existing_task = await FederationTask.find_one(
            FederationTask.fed_id == federation.fed_id,
            FederationTask.task_type == FederationTaskType.EXPORT,
            FederationTask.user.id == user_iid,
            FederationTask.status == TaskStatus.PENDING,
        )

        if existing_task:
            await self.event.reply(
                Doc(
                    Title(_("⏳ Export Already Queued")),
                    KeyValue(_("Federation"), federation.fed_name),
                    _(
                        "You already have an export task queued for this federation. "
                        "Please wait for it to complete before creating another one."
                    ),
                ).to_html()
            )
            return

        export_task = FederationTask(
            fed_id=federation.fed_id,
            task_type=FederationTaskType.EXPORT,
            fed_name=federation.fed_name,
            chat=self.connection.db_model.iid,
            user=user_iid,
            status=TaskStatus.PENDING,
            created_at=datetime.now(UTC),
        )
        await export_task.insert()

        await self.event.reply(
            Doc(
                Title(_("📤 Federation Ban List Export Started")),
                KeyValue(_("Federation"), federation.fed_name),
                KeyValue(_("Total bans"), ban_count),
                KeyValue(_("Status"), _("Queued for processing")),
                _("Your ban list will be sent to this chat shortly."),
            ).to_html()
        )
