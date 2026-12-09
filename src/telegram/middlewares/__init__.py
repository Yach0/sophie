from __future__ import annotations

from typing import Any

from aiogram import Dispatcher
from aiogram.fsm.middleware import FSMContextMiddleware
from aiogram.utils.i18n import ConstI18nMiddleware

from src.shared.config import CONFIG
from src.shared.utils.logger import log
from src.telegram.middlewares.admincache import AdmincacheMiddleware
from src.telegram.middlewares.args import ArgsMiddleware
from src.telegram.middlewares.beta import BetaMiddleware
from src.telegram.middlewares.connections import ConnectionsMiddleware
from src.telegram.middlewares.disabling import DisablingMiddleware
from src.telegram.middlewares.localization import LocalizationMiddleware
from src.telegram.middlewares.logic import OrMiddleware
from src.telegram.middlewares.media_group import MediaGroupAggregatorMiddleware, RedisMediaGroupAggregator
from src.telegram.middlewares.memory_debug import TracemallocMiddleware
from src.telegram.middlewares.save_chats import SaveChatsMiddleware
from src.telegram.middlewares.sentry_tracing import SentryTracingMiddleware
from src.telegram.services.application import ApplicationServices


def create_try_localization_middleware(services: ApplicationServices) -> OrMiddleware:
    localization_middleware = LocalizationMiddleware(services.locales)
    return OrMiddleware(
        localization_middleware,
        ConstI18nMiddleware(services.locales.default_locale, services.locales.i18n),
    )


def enable_middlewares(
    dispatcher: Dispatcher,
    services: ApplicationServices,
    metrics_middleware: Any | None = None,
) -> None:
    if CONFIG.debug_mode in ("normal", "high"):
        from .debug import EventSeparatorMiddleware

        dispatcher.update.outer_middleware(EventSeparatorMiddleware())

    if CONFIG.debug_mode == "high":
        from .debug import UpdateDebugMiddleware

        dispatcher.update.middleware(UpdateDebugMiddleware())

    # Album aggregation must precede FSM isolation or sibling album updates deadlock.
    # Sentry tracing runs right after aggregation (album idle time excluded) but before FSM and
    # SaveChats, so their spans are attributed to the update that produced them.
    outer_middlewares = dispatcher.update.outer_middleware
    fsm_index = next(
        (index for index, middleware in enumerate(outer_middlewares) if isinstance(middleware, FSMContextMiddleware)),
        None,
    )
    trailing_middlewares = tuple(outer_middlewares[fsm_index:]) if fsm_index is not None else ()
    for middleware in trailing_middlewares:
        outer_middlewares.unregister(middleware)
    outer_middlewares(MediaGroupAggregatorMiddleware(RedisMediaGroupAggregator(services.redis)))
    if CONFIG.sentry_url:
        outer_middlewares(SentryTracingMiddleware())
    for middleware in trailing_middlewares:
        outer_middlewares(middleware)

    dispatcher.update.middleware(LocalizationMiddleware(services.locales))

    if CONFIG.metrics_enable and metrics_middleware is not None:
        dispatcher.update.middleware(metrics_middleware)
        log.info("Metrics middleware registered")

    if CONFIG.proxy_enable:
        log.info("Enabled Proxy!")
        beta = BetaMiddleware()
        dispatcher.update.middleware(beta)
        dispatcher.shutdown.register(beta.close)

    dispatcher.message.middleware(ArgsMiddleware(i18n=services.locales.i18n))
    dispatcher.update.outer_middleware(SaveChatsMiddleware())
    dispatcher.update.middleware(AdmincacheMiddleware())
    dispatcher.update.middleware(ConnectionsMiddleware())
    dispatcher.message.middleware(DisablingMiddleware())

    if CONFIG.debug_mode == "high":
        from .debug import DataDebugMiddleware, HandlerDebugMiddleware

        dispatcher.update.middleware(DataDebugMiddleware())
        dispatcher.update.middleware(HandlerDebugMiddleware())

    if CONFIG.memory_debug:
        dispatcher.update.middleware(TracemallocMiddleware())
