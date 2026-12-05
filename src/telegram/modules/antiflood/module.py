from __future__ import annotations

from aiogram import Router

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest
from src.telegram.modules.antiflood.api import api_router
from src.telegram.modules.antiflood.bot import handlers, router, setup_bot_transport

module_manifest = ModuleManifest(
    name="antiflood",
    bot_router_factory=lambda: Router(name=router.name),
    api_router_factory=lambda: api_router,
    handlers=handlers,
    setup_bot=setup_bot_transport,
    title=l_("Antiflood"),
    emoji="📈",
    description=l_("Protect your chat from message flooding"),
)
