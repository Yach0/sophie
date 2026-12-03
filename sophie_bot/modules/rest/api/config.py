from asyncio import Lock
from time import monotonic

import structlog
from aiogram.exceptions import TelegramAPIError
from fastapi import APIRouter, Request
from pydantic import BaseModel

from sophie_bot.services.rest import ServicesDep

router = APIRouter(tags=["config"])
logger = structlog.get_logger(__name__)


class PublicConfigResponse(BaseModel):
    telegram_bot_username: str
    environment: str


@router.get("/config")
async def get_public_config(request: Request, services: ServicesDep) -> PublicConfigResponse:
    state = request.app.state
    if not hasattr(state, "bot_username_lock"):
        state.bot_username_lock = Lock()
    async with state.bot_username_lock:
        username: str = getattr(state, "bot_username", "")
        if not username and monotonic() >= getattr(state, "bot_username_retry_after", 0):
            try:
                username = (await services.bot.get_me()).username or ""
                state.bot_username = username
            except TelegramAPIError:
                logger.warning("Could not resolve Telegram bot username")
            if not username:
                state.bot_username_retry_after = monotonic() + 60

    return PublicConfigResponse(telegram_bot_username=username, environment=services.config.environment)
