from __future__ import annotations

from typing import Any, ClassVar

from aiogram.dispatcher.event.handler import CallbackType
from stfu_tg import Bold, Doc, Italic, KeyValue, Section, Spacer, Template

from sophie_bot.db.models.antiflood import AntifloodModel
from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from sophie_bot.utils.i18n import ngettext as pl_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.feature_flag import FeatureFlagFilter
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Shows antiflood protection settings."))
class AntifloodInfoHandler(SophieMessageHandler):
    """Handler for showing antiflood information."""

    bool_status: ClassVar[dict[bool, LazyProxy]] = {True: l_("Yes"), False: l_("No")}

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter(("antiflood", "flood")),
            UserRestricting(admin=True),
            FeatureFlagFilter("antiflood"),
        )

    async def handle(self) -> Any:
        connection = self.connection
        chat_iid = connection.db_model.iid

        model = await AntifloodModel.find_one(AntifloodModel.chat.id == chat_iid)

        if not model:
            doc = Doc(
                Section(
                    KeyValue(_("Antiflood"), self.bool_status[False]),
                    KeyValue(_("Messages limit"), _("Not configured")),
                    KeyValue(_("Time limit"), _("30 seconds")),
                    KeyValue(_("Actions"), _("Mute for 30 minutes (default)")),
                    title=_("📈 Antiflood Settings"),
                ),
                Spacer(),
                Template(_("Use {cmd} to enable antiflood protection"), cmd=Italic("/enable_antiflood <on/off>")),
                Template(_("Use {cmd} to set message count threshold"), cmd=Italic("/antiflood_count <count>")),
                Template(_("Use {cmd} to configure actions"), cmd=Italic("/antiflood_action")),
            )
            return await self.event.reply(str(doc))

        # Build actions text with plural support
        actions = model.actions or []
        if actions:
            actions_list = []
            for action in actions:
                definition = self.services.modules.actions.get(action.name)
                action_handler = self.services.modules.action_handlers.get(action.name)
                if not definition or not action_handler:
                    continue

                action_text = action_handler.description(definition.load_data(action.data))
                actions_list.append(f"{definition.icon} {definition.title}: {action_text}")

            actions_text = "\n".join(actions_list)
            actions_header = pl_("Action", "Actions", len(actions))
        else:
            actions_text = _("Mute for 30 minutes (default)")
            actions_header = _("Actions")

        doc = Doc(
            Section(
                KeyValue(_("Antiflood"), self.bool_status[bool(model.enabled)]),
                KeyValue(_("Messages limit"), Bold(str(model.message_count))),
                KeyValue(_("Time limit"), _("30 seconds")),
                KeyValue(actions_header, actions_text),
                title=_("📈 Antiflood Settings"),
            ),
            Spacer(),
            Template(_("Use {cmd} to enable antiflood protection"), cmd=Italic("/enable_antiflood <on/off>")),
            Template(_("Use {cmd} to set message count threshold"), cmd=Italic("/antiflood_count <count>")),
            Template(_("Use {cmd} to configure actions"), cmd=Italic("/antiflood_action")),
        )
        await self.event.reply(str(doc))
        return None
