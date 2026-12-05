"""End-to-end fixtures backed by explicit application-owned test resources."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Bot, Dispatcher, Router
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import BotFullInfo, ChatMemberMember, ChatMemberRestricted, ChatPermissions, User
from aiogram_test_framework import TestClient
from aiogram_test_framework.mock_bot import MockBot
from aiogram_test_framework.request_capture import RequestCapture
from fakeredis import FakeAsyncRedis

from sophie_bot.db.cache.locale import LocaleStore
from sophie_bot.utils.cached import RedisCache
from src.shared.config import CONFIG
from src.shared.services.db import DatabaseResources
from src.shared.services.i18n import i18n
from src.telegram.middlewares import enable_middlewares
from src.telegram.modules import assemble_bot_modules, discover_modules, initialize_modules
from src.telegram.modules.utils_.delayed_delete import DelayedDeletionService
from src.telegram.services.application import ApplicationServices
from tests.e2e.helpers import TEST_BOT_USERNAME
from tests.utils.db_fixture import MOCK_MONGO, cleanup_beanie


@pytest_asyncio.fixture(scope="session")
async def test_services(db_init: Any) -> AsyncGenerator[ApplicationServices]:
    redis = FakeAsyncRedis(decode_responses=False, single_connection_client=True)
    capture = RequestCapture()
    bot = MockBot(
        capture=capture,
        token=CONFIG.token,
        bot_id=CONFIG.bot_id,
        bot_username=TEST_BOT_USERNAME,
        bot_first_name="Sophie",
    )
    bot.get_chat_administrators = AsyncMock(return_value=[])
    cache = RedisCache(redis)
    services = ApplicationServices(
        bot=bot,
        redis=redis,
        db=DatabaseResources(mongo=MOCK_MONGO, database=db_init, initialized=True),
        cache=cache,
        locales=LocaleStore(cache, i18n, CONFIG.default_locale),
        deletions=DelayedDeletionService(bot),
        modules=discover_modules(CONFIG.modules_load, CONFIG.modules_not_load),
        background_tasks=set(),
    )
    await initialize_modules(services)
    yield services
    await services.close()


@pytest_asyncio.fixture(scope="session")
async def test_dispatcher(
    test_services: ApplicationServices,
) -> AsyncGenerator[Dispatcher]:
    """Create one dispatcher with the production module and middleware ordering."""
    fsm_redis = FakeAsyncRedis(decode_responses=False, single_connection_client=True)
    storage = RedisStorage(
        redis=fsm_redis,
        key_builder=DefaultKeyBuilder(prefix="test_fsm"),
    )
    dispatcher = Dispatcher(
        storage=storage,
        events_isolation=SimpleEventIsolation(),
    )
    dispatcher.workflow_data["services"] = test_services
    await assemble_bot_modules(dispatcher, test_services)
    enable_middlewares(dispatcher, test_services, None)

    yield dispatcher

    await storage.close()


@pytest_asyncio.fixture
async def test_client(
    test_dispatcher: Dispatcher,
    test_services: ApplicationServices,
    monkeypatch: pytest.MonkeyPatch,
    bot_full_info: BotFullInfo,
) -> AsyncGenerator[TestClient]:
    """Exercise handlers through the explicit MockBot owned by test services."""
    bot = test_services.bot
    capture = bot.capture
    # The upstream mock captures writes but does not retain Telegram member state.
    # Keep the external API state independent of Sophie's snapshot collection.
    members: dict[tuple[int, int], ChatMemberMember | ChatMemberRestricted] = {}
    original_response = bot.session._generate_response

    def telegram_response(bot: Bot, method_name: str, params: dict[str, Any]) -> Any:
        if method_name == "getMe":
            return bot_full_info.model_copy(update={"id": bot.id, "username": TEST_BOT_USERNAME})
        member_key = (params.get("chat_id", 0), params.get("user_id", 0))
        if method_name == "restrictChatMember":
            permissions = ChatPermissions(**params["permissions"])
            user = User(id=member_key[1], is_bot=False, first_name="TestUser")
            if all(permissions.model_dump().values()):
                members[member_key] = ChatMemberMember(user=user)
            else:
                members[member_key] = ChatMemberRestricted(
                    user=user,
                    is_member=True,
                    until_date=params.get("until_date", datetime.fromtimestamp(0, UTC)),
                    **permissions.model_dump(),
                )
            return True
        if method_name == "getChatMember" and member_key in members:
            return members[member_key]
        response = original_response(bot=bot, method_name=method_name, params=params)
        if method_name == "getChat":
            return response.model_copy(
                update={"permissions": ChatPermissions(**dict.fromkeys(ChatPermissions.model_fields, True))}
            )
        return response

    monkeypatch.setattr(bot.session, "_generate_response", telegram_response)
    client = TestClient(dispatcher=test_dispatcher, bot=bot, capture=capture)
    try:
        yield client
    finally:
        await test_dispatcher.storage.redis.flushall()
        await test_services.redis.flushall()
        client.reset()


@pytest_asyncio.fixture(autouse=True)
async def clean_db(db_init: Any) -> AsyncGenerator[None]:
    """Give every E2E test an empty database."""
    yield
    await cleanup_beanie()


@pytest_asyncio.fixture
async def extra_router(test_dispatcher: Dispatcher) -> AsyncGenerator[Any]:
    """Attach and later detach a test-only router."""
    attached: list[Router] = []

    def include(router: Router) -> Router:
        test_dispatcher.include_router(router)
        attached.append(router)
        return router

    yield include

    for router in attached:
        test_dispatcher.sub_routers.remove(router)
        router._parent_router = None
