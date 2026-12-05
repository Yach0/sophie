from __future__ import annotations

from aiogram import Router
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from stfu_tg import Doc

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest, track_scheduler_callback
from src.telegram.modules.restrictions.actions.ban import (
    BanModernAction,
)
from src.telegram.modules.restrictions.actions.ban import (
    build_action_wizard_specs as build_ban_action_wizard_specs,
)
from src.telegram.modules.restrictions.actions.kick import KickModernAction
from src.telegram.modules.restrictions.actions.mute import (
    MuteModernAction,
)
from src.telegram.modules.restrictions.actions.mute import (
    build_action_wizard_specs as build_mute_action_wizard_specs,
)
from src.telegram.modules.restrictions.handlers import (
    BanUserHandler,
    KickUserHandler,
    MuteUserHandler,
    SilentBanUserHandler,
    SilentKickUserHandler,
    SilentMuteUserHandler,
    SilentTempBanUserHandler,
    SilentTempMuteUserHandler,
    TempBanUserHandler,
    TempMuteUserHandler,
    UnbanUserHandler,
    UnmuteUserHandler,
)
from src.telegram.modules.restrictions.schedules.restore_permissions import RestorePermissions
from src.telegram.services.application import ApplicationServices

router = Router(name="restrictions")


def build_action_wizards() -> dict:
    return {
        **build_ban_action_wizard_specs(),
        **build_mute_action_wizard_specs(),
    }


def setup_scheduler(scheduler: AsyncIOScheduler, services: ApplicationServices) -> None:
    scheduler.add_job(
        track_scheduler_callback(RestorePermissions(services).handle, services),
        "interval",
        seconds=10,
        jobstore="ram",
    )


module_manifest = ModuleManifest(
    name="restrictions",
    bot_router_factory=lambda: Router(name=router.name),
    handlers=(
        KickUserHandler,
        SilentKickUserHandler,
        BanUserHandler,
        SilentBanUserHandler,
        TempBanUserHandler,
        SilentTempBanUserHandler,
        MuteUserHandler,
        SilentMuteUserHandler,
        TempMuteUserHandler,
        SilentTempMuteUserHandler,
        UnmuteUserHandler,
        UnbanUserHandler,
    ),
    title=l_("Restrictions"),
    emoji="🛑",
    description=l_("Manage user restrictions in chats"),
    info=LazyProxy(
        lambda: Doc(
            l_("Provides commands to restrict users in chats."),
            l_("Includes ban, kick, mute, and temporary restrictions."),
        )
    ),
    modern_actions=(KickModernAction, BanModernAction, MuteModernAction),
    build_action_wizards=build_action_wizards,
    setup_scheduler=setup_scheduler,
)
