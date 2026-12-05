from __future__ import annotations

from aiogram import Router
from stfu_tg import Doc

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest
from src.telegram.modules.purges.handlers.button import LegacyDelMsgButton
from src.telegram.modules.purges.handlers.delete import DelMsgCmdHandler
from src.telegram.modules.purges.handlers.purge import PurgeMessagesHandler
from src.telegram.modules.purges.magic_handlers.modern_filter import DelMsgModern

router = Router(name="purges")


module_manifest = ModuleManifest(
    name="purges",
    bot_router_factory=lambda: Router(name=router.name),
    handlers=(
        DelMsgCmdHandler,
        PurgeMessagesHandler,
        LegacyDelMsgButton,
    ),
    title=l_("Purges"),
    emoji="🗑",
    description=l_("Delete messages in bulk"),
    info=LazyProxy(
        lambda: Doc(
            l_("Allows administrators to delete multiple messages at once."),
            l_("Useful for cleaning up chat history and removing unwanted content."),
        )
    ),
    modern_actions=(DelMsgModern,),
)
