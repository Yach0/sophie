from __future__ import annotations

from aiogram import Router
from stfu_tg import Doc

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest
from src.telegram.modules.locks.handlers.lock import LockHandler
from src.telegram.modules.locks.handlers.lockable import ListLockableHandler
from src.telegram.modules.locks.handlers.locklanguages import ListLockLanguagesHandler
from src.telegram.modules.locks.handlers.locks_list import LocksListHandler
from src.telegram.modules.locks.handlers.locksticker import LockStickerHandler
from src.telegram.modules.locks.handlers.unlock import UnlockHandler
from src.telegram.modules.locks.handlers.unlock_all import UnlockAllCallbackHandler
from src.telegram.modules.locks.handlers.unlock_all_cmd import UnlockAllCmdHandler
from src.telegram.modules.locks.middlewares.enforcer import LocksEnforcerMiddleware
from src.telegram.modules.locks.middlewares.reaction_enforcer import ReactionLocksEnforcerMiddleware
from src.telegram.services.application import ApplicationServices

from .api import api_router

router = Router(name="locks")


__all__ = (
    "api_router",
    "router",
)


async def setup_bot(bot_router: Router, _services: ApplicationServices) -> None:
    bot_router.message.outer_middleware(LocksEnforcerMiddleware())
    bot_router.edited_message.outer_middleware(LocksEnforcerMiddleware())
    bot_router.message_reaction.outer_middleware(ReactionLocksEnforcerMiddleware())


module_manifest = ModuleManifest(
    name="locks",
    bot_router_factory=lambda: Router(name=router.name),
    api_router_factory=lambda: api_router,
    handlers=(
        ListLockableHandler,
        LockHandler,
        UnlockHandler,
        LockStickerHandler,
        LocksListHandler,
        ListLockLanguagesHandler,
        UnlockAllCmdHandler,
        UnlockAllCallbackHandler,
    ),
    setup_bot=setup_bot,
    title=l_("Locks"),
    emoji="🔓",
    description=l_("Lock specific message types in chats"),
    info=LazyProxy(
        lambda: Doc(
            l_("Allows administrators to lock specific types of messages in chats."),
            l_(
                "Prevents users from sending certain content types like stickers, GIFs, "
                "URLs, sticker packs, and languages."
            ),
        )
    ),
    advertise_wiki_page=True,
)
