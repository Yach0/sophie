from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import sentry_sdk
from aiogram.types import Chat, Message, TelegramObject, Update, User

from src.telegram.middlewares.sentry_tracing import SentryTracingMiddleware


@pytest.fixture
def mock_update() -> Update:
    user = User(id=123, is_bot=False, first_name="Test")
    chat = Chat(id=456, type="private")
    message = Message(message_id=1, date=datetime.now(UTC), chat=chat, from_user=user, text="/start")
    return Update(update_id=1, message=message)


@pytest.mark.asyncio
async def test_starts_span_for_update(mock_update: Update) -> None:
    middleware = SentryTracingMiddleware()
    handler = AsyncMock(return_value="ok")
    span = MagicMock()
    span.__enter__.return_value = span
    span.__exit__.return_value = False
    data = {"services": SimpleNamespace(redis=object())}

    with (
        patch("src.telegram.middlewares.sentry_tracing.sentry_sdk.start_span", return_value=span) as start_span,
    ):
        result = await middleware(handler, mock_update, data)

    assert result == "ok"
    handler.assert_awaited_once_with(mock_update, data)
    start_span.assert_called_once()
    assert start_span.call_args.kwargs["name"] == "command:start"
    assert start_span.call_args.kwargs["parent_span"] is None
    attributes = start_span.call_args.kwargs["attributes"]
    assert attributes["sentry.op"] == "bot.update"
    assert attributes["update_type"] == "message"
    assert attributes["command"] == "start"


@pytest.mark.asyncio
async def test_span_wraps_handler_exception(mock_update: Update) -> None:
    """The span context must exit (via __exit__) even when the handler raises."""
    middleware = SentryTracingMiddleware()
    handler = AsyncMock(side_effect=ValueError("boom"))
    span = MagicMock()
    span.__enter__.return_value = span
    span.__exit__.return_value = False
    data = {"services": SimpleNamespace(redis=object())}

    with (
        patch("src.telegram.middlewares.sentry_tracing.sentry_sdk.start_span", return_value=span),
        pytest.raises(ValueError, match="boom"),
    ):
        await middleware(handler, mock_update, data)

    span.__exit__.assert_called_once()


@pytest.mark.asyncio
async def test_concurrent_updates_get_isolated_scopes_and_traces(mock_update: Update) -> None:
    """Concurrent updates must not share a Sentry scope or trace ID (SOPHIE-2CW)."""
    middleware = SentryTracingMiddleware()
    seen: list[tuple[int, str | None]] = []
    both_started = asyncio.Barrier(2)

    async def handler(_event: TelegramObject, _data: dict[str, Any]) -> None:
        await both_started.wait()
        seen.append((id(sentry_sdk.get_isolation_scope()), sentry_sdk.get_traceparent()))

    outer_scope = sentry_sdk.get_isolation_scope()
    outer_traceparent = sentry_sdk.get_traceparent()

    await asyncio.gather(middleware(handler, mock_update, {}), middleware(handler, mock_update, {}))

    assert len(seen) == 2
    (scope_a, trace_a), (scope_b, trace_b) = seen
    assert scope_a != scope_b
    assert id(outer_scope) not in (scope_a, scope_b)
    assert trace_a is not None and trace_b is not None
    assert trace_a.split("-")[0] != trace_b.split("-")[0]
    # The caller's (polling loop's) scope and trace are left untouched.
    assert sentry_sdk.get_isolation_scope() is outer_scope
    assert sentry_sdk.get_traceparent() == outer_traceparent
