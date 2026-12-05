from __future__ import annotations

from aiogram import Router
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest, track_scheduler_callback
from src.telegram.modules.communities.handlers.cban import CommunityBanHandler, SilentCommunityBanHandler
from src.telegram.modules.communities.handlers.uncban import CommunityUnbanHandler
from src.telegram.modules.communities.middlewares.check_cban import CommunityBanMiddleware
from src.telegram.modules.communities.schedules.process_bans import ProcessCommunityBans
from src.telegram.services.application import ApplicationServices

router = Router(name="communities")


async def setup_bot(bot_router: Router, _services: ApplicationServices) -> None:
    bot_router.message.outer_middleware(CommunityBanMiddleware())


def setup_scheduler(scheduler: AsyncIOScheduler, services: ApplicationServices) -> None:
    scheduler.add_job(
        track_scheduler_callback(ProcessCommunityBans(services).handle, services),
        "interval",
        seconds=10,
        jobstore="ram",
    )


module_manifest = ModuleManifest(
    name="communities",
    bot_router_factory=lambda: Router(name=router.name),
    handlers=(
        CommunityBanHandler,
        SilentCommunityBanHandler,
        CommunityUnbanHandler,
    ),
    setup_bot=setup_bot,
    setup_scheduler=setup_scheduler,
    title=l_("Communities"),
    emoji="🌐",
    description=l_("Manage bans across Telegram communities"),
    info=l_(
        "Communities let you ban a user from every chat of a Telegram community Sophie is in "
        "with a single command, and keep the ban enforced for users who post or join later."
    ),
)
