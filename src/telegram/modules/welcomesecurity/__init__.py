from __future__ import annotations

from aiogram import Router
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules import ModuleManifest, track_scheduler_callback
from src.telegram.modules.welcomesecurity.handlers.captcha_confirm import (
    CaptchaConfirmHandler,
)
from src.telegram.modules.welcomesecurity.handlers.captcha_get import CaptchaGetHandler
from src.telegram.modules.welcomesecurity.handlers.chat_join_request import (
    ChatJoinRequestHandler,
)
from src.telegram.modules.welcomesecurity.handlers.enable_welcomemute import (
    EnableWelcomeMute,
)
from src.telegram.modules.welcomesecurity.handlers.enable_ws import (
    EnableWelcomeCaptchaHandlerABC,
)
from src.telegram.modules.welcomesecurity.handlers.legacy_button import (
    LegacyStableWSButtonRedirectHandler,
    LegacyWSButtonHandler,
)
from src.telegram.modules.welcomesecurity.handlers.set_security_message import (
    DelSecurityMessageHandler,
    SetSecurityMessageHandler,
)
from src.telegram.modules.welcomesecurity.handlers.status_overall import (
    WelcomeSecurityExpireHandler,
    WelcomeSecuritySettingsShowHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_captcha_callback_handler import (
    WelcomeSecurityCaptchaCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_cleanup_callback_handler import (
    WelcomeSecurityCleanupCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_duration_callback_handler import (
    WelcomeSecurityDurationCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_edit_callback_handler import (
    WelcomeSecurityEditCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_expiry_callback_handler import (
    WelcomeSecurityExpiryCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_home_callback_handler import (
    WelcomeSecurityHomeCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_media_callback_handler import (
    WelcomeSecurityMediaCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_message_callback_handler import (
    WelcomeSecurityMessageCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_message_input_handler import (
    WelcomeSecurityMessageInputHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_panel_handler import WelcomeSecurityPanelHandler
from src.telegram.modules.welcomesecurity.handlers.welcome_security_pending_callback_handler import (
    WelcomeSecurityPendingCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_reset_callback_handler import (
    WelcomeSecurityResetCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_reset_confirm_callback_handler import (
    WelcomeSecurityResetConfirmCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_set_duration_callback_handler import (
    WelcomeSecuritySetDurationCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_set_expiry_callback_handler import (
    WelcomeSecuritySetExpiryCallbackHandler,
)
from src.telegram.modules.welcomesecurity.handlers.welcome_security_welcome_cleanup_callback_handler import (
    WelcomeSecurityWelcomeCleanupCallbackHandler,
)
from src.telegram.modules.welcomesecurity.middlewares.lock_muted_users import (
    LockMutedUsers,
)
from src.telegram.modules.welcomesecurity.schedules.kick_unpassed_users import KickUnpassedUsers
from src.telegram.services.application import ApplicationServices

router = Router(name="welcomesecurity")


async def setup_bot(bot_router: Router, _services: ApplicationServices) -> None:
    bot_router.message.outer_middleware(LockMutedUsers())


def setup_scheduler(scheduler: AsyncIOScheduler, services: ApplicationServices) -> None:
    scheduler.add_job(
        track_scheduler_callback(KickUnpassedUsers(services).handle, services),
        "interval",
        minutes=10,
        jobstore="ram",
    )


module_manifest = ModuleManifest(
    name="welcomesecurity",
    bot_router_factory=lambda: Router(name=router.name),
    handlers=(
        CaptchaGetHandler,
        LegacyWSButtonHandler,
        CaptchaConfirmHandler,
        ChatJoinRequestHandler,
        WelcomeSecurityPanelHandler,
        WelcomeSecurityCaptchaCallbackHandler,
        WelcomeSecurityMediaCallbackHandler,
        WelcomeSecurityCleanupCallbackHandler,
        WelcomeSecurityWelcomeCleanupCallbackHandler,
        WelcomeSecuritySetExpiryCallbackHandler,
        WelcomeSecuritySetDurationCallbackHandler,
        WelcomeSecurityResetCallbackHandler,
        WelcomeSecurityResetConfirmCallbackHandler,
        WelcomeSecurityExpiryCallbackHandler,
        WelcomeSecurityDurationCallbackHandler,
        WelcomeSecurityMessageCallbackHandler,
        WelcomeSecurityEditCallbackHandler,
        WelcomeSecurityPendingCallbackHandler,
        WelcomeSecurityHomeCallbackHandler,
        WelcomeSecurityMessageInputHandler,
        EnableWelcomeCaptchaHandlerABC,
        EnableWelcomeMute,
        SetSecurityMessageHandler,
        DelSecurityMessageHandler,
        WelcomeSecuritySettingsShowHandler,
        WelcomeSecurityExpireHandler,
        LegacyStableWSButtonRedirectHandler,
    ),
    setup_bot=setup_bot,
    setup_scheduler=setup_scheduler,
    title=l_("Welcome Security"),
    emoji="🛡️",
    description=l_("Protect your chat from bots and verify new users"),
    info=l_(
        "Welcome Security contains a bunch of tools that can help filter bots that try to join your groups, "
        "as well as make sure the new users acknowledged the chat rules before being able to speak"
    ),
)
