from aiogram import Router
from stfu_tg import Doc

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest
from src.telegram.modules.warns.action_config import (
    WarnEachActionCallback,
    WarnEachActionInput,
    WarnEachActionInputCleanup,
    WarnEachActionWizard,
    WarnMaxActionCallback,
    WarnMaxActionInput,
    WarnMaxActionInputCleanup,
    WarnMaxActionWizard,
)
from src.telegram.modules.warns.api import api_router
from src.telegram.modules.warns.handlers import (
    DeleteWarnCallbackHandler,
    ResetAllWarnsCallbackHandler,
    ResetAllWarnsHandler,
    ResetWarnsCallbackHandler,
    ResetWarnsHandler,
    WarnActionHandler,
    WarnLimitHandler,
    WarnsGroupHandler,
    WarnsPMHandler,
)
from src.telegram.modules.warns.handlers.warn import WarnHandler
from src.telegram.modules.warns.handlers.warn_expiration import DisableWarnExpirationHandler, WarnExpirationHandler
from src.telegram.modules.warns.magic_handlers.modern_action import (
    WarnModernAction,
    build_action_wizard_specs,
)

__all__ = ("api_router",)


router = Router(name="warns")


module_manifest = ModuleManifest(
    name="warns",
    bot_router_factory=lambda: Router(name=router.name),
    api_router_factory=lambda: api_router,
    handlers=(
        WarnHandler,
        WarnsGroupHandler,
        WarnsPMHandler,
        ResetWarnsHandler,
        ResetAllWarnsHandler,
        DeleteWarnCallbackHandler,
        ResetWarnsCallbackHandler,
        ResetAllWarnsCallbackHandler,
        WarnLimitHandler,
        WarnExpirationHandler,
        DisableWarnExpirationHandler,
        WarnActionHandler,
        WarnEachActionWizard,
        WarnEachActionCallback,
        WarnEachActionInput,
        WarnEachActionInputCleanup,
        WarnMaxActionWizard,
        WarnMaxActionCallback,
        WarnMaxActionInput,
        WarnMaxActionInputCleanup,
    ),
    title=l_("Warnings"),
    emoji="⚠️",
    info=LazyProxy(
        lambda: Doc(
            l_("Warns users in the chat to keep it safe."),
            l_("You can set a max warning limit and an action to take when the limit is reached."),
        )
    ),
    modern_actions=(WarnModernAction,),
    build_action_wizards=build_action_wizard_specs,
)
