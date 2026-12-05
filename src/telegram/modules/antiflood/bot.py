from __future__ import annotations

from typing import Any

from aiogram import Router

from src.telegram.modules.antiflood.action_config import (
    AntifloodActionCallback,
    AntifloodActionInput,
    AntifloodActionInputCleanup,
    AntifloodActionWizard,
)
from src.telegram.modules.antiflood.handlers import (
    AntifloodInfoHandler,
    AntifloodSetCountHandler,
    EnableAntifloodHandler,
)
from src.telegram.modules.antiflood.middlewares.enforcer import AntifloodEnforcerMiddleware
from src.telegram.services.application import ApplicationServices
from src.telegram.utils.handlers import SophieBaseHandler

router = Router(name="antiflood")

handlers: tuple[type[SophieBaseHandler[Any]], ...] = (
    AntifloodInfoHandler,
    EnableAntifloodHandler,
    AntifloodSetCountHandler,
    AntifloodActionWizard,
    AntifloodActionCallback,
    AntifloodActionInput,
    AntifloodActionInputCleanup,
)


async def setup_bot_transport(bot_router: Router, services: ApplicationServices) -> None:
    bot_router.message.outer_middleware(AntifloodEnforcerMiddleware(services))
