from __future__ import annotations

from aiogram import Router
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest, track_scheduler_callback
from src.telegram.modules.federations.api import api_router as federations_api_router
from src.telegram.modules.federations.handlers.accept_transfer import AcceptTransferHandler
from src.telegram.modules.federations.handlers.admins import FederationAdminsHandler
from src.telegram.modules.federations.handlers.ban import FederationBanHandler, SilentFederationBanHandler
from src.telegram.modules.federations.handlers.banlist import FederationBanListHandler
from src.telegram.modules.federations.handlers.chats import FederationChatsHandler
from src.telegram.modules.federations.handlers.create import CreateFederationHandler
from src.telegram.modules.federations.handlers.delete import FederationDeleteCallbackHandler, FederationDeleteHandler
from src.telegram.modules.federations.handlers.demote import FederationDemoteHandler
from src.telegram.modules.federations.handlers.fcheck_group import FederationCheckGroupHandler
from src.telegram.modules.federations.handlers.fcheck_pm import FederationCheckPMHandler
from src.telegram.modules.federations.handlers.import_banlist import FederationImportHandler
from src.telegram.modules.federations.handlers.info import FederationInfoHandler
from src.telegram.modules.federations.handlers.join import JoinFederationHandler
from src.telegram.modules.federations.handlers.leave import LeaveFederationHandler
from src.telegram.modules.federations.handlers.logs import SetFederationLogHandler, UnsetFederationLogHandler
from src.telegram.modules.federations.handlers.promote import FederationPromoteHandler
from src.telegram.modules.federations.handlers.rename import FederationRenameHandler
from src.telegram.modules.federations.handlers.subscribe import SubscribeFederationHandler, UnsubscribeFederationHandler
from src.telegram.modules.federations.handlers.transfer import TransferOwnershipHandler
from src.telegram.modules.federations.handlers.unban import FederationUnbanHandler
from src.telegram.modules.federations.middlewares.check_fban import FedBanMiddleware
from src.telegram.modules.federations.schedules.cleanup_tasks import CleanupOldTasks
from src.telegram.modules.federations.schedules.process_bans import ProcessFederationBans
from src.telegram.modules.federations.schedules.process_exports import ProcessFederationExports
from src.telegram.modules.federations.schedules.process_imports import ProcessFederationImports
from src.telegram.services.application import ApplicationServices

api_router = federations_api_router
router = Router(name="federations")


async def setup_bot(bot_router: Router, _services: ApplicationServices) -> None:
    bot_router.message.outer_middleware(FedBanMiddleware())


def setup_scheduler(scheduler: AsyncIOScheduler, services: ApplicationServices) -> None:
    scheduler.add_job(
        track_scheduler_callback(ProcessFederationBans(services).handle, services),
        "interval",
        seconds=10,
        jobstore="ram",
    )
    scheduler.add_job(
        track_scheduler_callback(ProcessFederationImports(services).handle, services),
        "interval",
        seconds=30,
        jobstore="ram",
    )
    scheduler.add_job(
        track_scheduler_callback(ProcessFederationExports(services).handle, services),
        "interval",
        seconds=30,
        jobstore="ram",
    )
    # This also reaps orphaned tasks; users should not wait hours for a failure.
    scheduler.add_job(
        track_scheduler_callback(CleanupOldTasks(services).handle, services),
        "interval",
        minutes=5,
        jobstore="ram",
    )


module_manifest = ModuleManifest(
    name="federations",
    bot_router_factory=lambda: Router(name=router.name),
    api_router_factory=lambda: api_router,
    handlers=(
        CreateFederationHandler,
        JoinFederationHandler,
        LeaveFederationHandler,
        FederationInfoHandler,
        FederationBanHandler,
        SilentFederationBanHandler,
        FederationUnbanHandler,
        FederationBanListHandler,
        FederationCheckGroupHandler,
        FederationCheckPMHandler,
        TransferOwnershipHandler,
        AcceptTransferHandler,
        SetFederationLogHandler,
        UnsetFederationLogHandler,
        SubscribeFederationHandler,
        UnsubscribeFederationHandler,
        FederationImportHandler,
        FederationRenameHandler,
        FederationDeleteHandler,
        FederationDeleteCallbackHandler,
        FederationChatsHandler,
        FederationAdminsHandler,
        FederationPromoteHandler,
        FederationDemoteHandler,
    ),
    setup_bot=setup_bot,
    setup_scheduler=setup_scheduler,
    title=l_("Federations"),
    emoji="🏛",
    description=l_("Manage federations across multiple chats"),
    info=l_(
        "Federations allow you to manage multiple chats as a group. "
        "You can ban users across all chats in a federation, "
        "subscribe to other federations, and manage permissions."
    ),
)
