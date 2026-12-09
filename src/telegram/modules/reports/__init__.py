from aiogram import Router
from stfu_tg import Doc

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest

from .handlers.report import ReportHandler
from .handlers.report_action import ReportActionHandler

router = Router(name="reports")


module_manifest = ModuleManifest(
    name="reports",
    bot_router_factory=lambda: Router(name=router.name),
    handlers=(ReportHandler, ReportActionHandler),
    title=l_("Reports"),
    emoji="📢",
    description=l_("Report messages to chat admins"),
    info=LazyProxy(
        lambda: Doc(
            l_("Allows users to report messages to chat administrators."),
            l_("Admins with permission to restrict members can warn, mute, or ban the reported user from the report."),
            l_("Each report accepts one action. Mutes and bans have no time limit. Muting requires a supergroup."),
        )
    ),
)
