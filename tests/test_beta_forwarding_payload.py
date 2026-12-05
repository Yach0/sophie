from __future__ import annotations

import json
from datetime import UTC, datetime
from functools import partial
from typing import Literal
from unittest.mock import AsyncMock

import httpx2
import pytest
from aiogram import Dispatcher
from aiogram.types import CallbackQuery, Chat, InaccessibleMessage, InlineQuery, Message, PollAnswer, Update, User

from sophie_bot.config import CONFIG
from sophie_bot.db.models import BetaModeModel, ChatModel
from sophie_bot.db.models.beta import CurrentMode
from src.telegram.middlewares import enable_middlewares
from src.telegram.middlewares.beta import BetaMiddleware
from src.telegram.middlewares.save_chats import SaveChatsMiddleware
from src.telegram.services.application import ApplicationServices

RICH_MESSAGE_UPDATE: dict = {
    "update_id": 1,
    "callback_query": {
        "id": "2077939772276452595",
        "chat_instance": "2043431885968881451",
        "data": "pmhelpmod:ai:1",
        "from": {"id": 483808054, "is_bot": False, "first_name": "yachu"},
        "message": {
            "message_id": 2467647,
            "date": 1784942750,
            "chat": {"id": 483808054, "type": "private"},
            "rich_message": {
                "blocks": [
                    {"type": "heading", "text": "Help", "size": 1},
                    {"type": "paragraph", "text": "There are three ways to find your way around Sophie:"},
                    {
                        "type": "list",
                        "items": [{"label": "•", "blocks": [{"type": "paragraph", "text": "Ask in your words"}]}],
                    },
                ]
            },
        },
    },
}


def test_forwarded_payload_stays_parsable_by_the_receiving_instance() -> None:
    update = Update.model_validate(RICH_MESSAGE_UPDATE)

    payload = json.loads(BetaMiddleware().get_data(update))

    # Discriminator tags are field defaults; dropping them made the payload unparsable (SOPHIE-284).
    assert [block["type"] for block in payload["callback_query"]["message"]["rich_message"]["blocks"]] == [
        "heading",
        "paragraph",
        "list",
    ]
    assert Update.model_validate(payload) == update


def test_forwarded_payload_drops_bot_default_sentinels() -> None:
    update = Update.model_validate(
        {
            "update_id": 2,
            "message": {
                "message_id": 1,
                "date": 1784942750,
                "chat": {"id": 483808054, "type": "private"},
                "text": "https://example.com",
                "link_preview_options": {"url": "https://example.com"},
            },
        }
    )

    payload = json.loads(BetaMiddleware().get_data(update))

    # Unset LinkPreviewOptions fields hold Default sentinels pydantic cannot serialize.
    assert payload["message"]["link_preview_options"] == {
        "is_disabled": None,
        "url": "https://example.com",
        "prefer_small_media": None,
        "prefer_large_media": None,
        "show_above_text": None,
    }
    forwarded = Update.model_validate(payload)
    assert forwarded.message is not None
    assert forwarded.message.text == "https://example.com"


def test_forwarded_payload_keeps_dates_as_unix_timestamps() -> None:
    update = Update.model_validate(RICH_MESSAGE_UPDATE)

    payload = json.loads(BetaMiddleware().get_data(update))

    assert payload["callback_query"]["message"]["date"] == 1784942750


async def test_forwarding_posts_serialized_update_and_closes_client(
    monkeypatch: pytest.MonkeyPatch, test_services: ApplicationServices
) -> None:
    received: list[httpx2.Request] = []

    def respond(request: httpx2.Request) -> httpx2.Response:
        received.append(request)
        if request.url.path == "/redirect":
            return httpx2.Response(307, headers={"Location": "/webhook"})
        return httpx2.Response(200)

    monkeypatch.setattr(httpx2, "AsyncClient", partial(httpx2.AsyncClient, transport=httpx2.MockTransport(respond)))
    monkeypatch.setattr(CONFIG, "proxy_enable", True)
    dispatcher = Dispatcher()
    enable_middlewares(dispatcher, test_services)
    (beta,) = (middleware for middleware in dispatcher.update.middleware if isinstance(middleware, BetaMiddleware))
    payload = beta.get_data(Update.model_validate(RICH_MESSAGE_UPDATE))
    client = beta.get_session()
    try:
        await beta.send_request(payload, "https://beta.example/redirect")
        assert beta.get_session() is client
    finally:
        await dispatcher.emit_shutdown()

    assert client.is_closed
    assert [request.url.path for request in received] == ["/redirect", "/webhook"]
    for request in received:
        assert request.method == "POST"
        assert request.content == payload.encode()
        assert request.headers["Content-Type"] == "text/plain; charset=utf-8"


@pytest.mark.parametrize("chat_mode", (CurrentMode.beta, CurrentMode.stable, None))
async def test_callback_routes_by_its_message_chat(
    chat_mode: CurrentMode | None,
    db_init: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = User(id=7_650_321_002, is_bot=False, first_name="User")
    chat = Chat(id=-1007650321002, type="supergroup", title="Group")
    actor = await ChatModel.upsert_user(user)
    actor_mode = CurrentMode.stable if chat_mode is CurrentMode.beta else CurrentMode.beta
    await BetaModeModel.set_mode(actor.iid, actor_mode)
    if chat_mode is not None:
        group = await ChatModel.upsert_group(chat)
        await BetaModeModel.set_mode(group.iid, chat_mode)
    else:
        monkeypatch.setattr("src.telegram.middlewares.beta.GlobalSettings.get_by_key", AsyncMock(return_value=None))

    message = (
        InaccessibleMessage(chat=chat, message_id=1)
        if chat_mode is CurrentMode.stable
        else Message(chat=chat, message_id=1, date=datetime.now(UTC))
    )
    update = Update(
        update_id=1,
        callback_query=CallbackQuery(
            id="callback",
            chat_instance="instance",
            from_user=user,
            message=message,
            data="group-button",
        ),
    )
    beta = BetaMiddleware()
    forward = AsyncMock()
    stable = AsyncMock()
    monkeypatch.setattr(beta, "send_request", forward)
    data: dict[str, object] = {"event_from_user": user}
    if chat_mode is None:
        data["event_chat"] = chat
    try:
        await SaveChatsMiddleware()(partial(beta, stable), update, data)

        if chat_mode is CurrentMode.beta:
            forward.assert_awaited_once()
            stable.assert_not_awaited()
        else:
            forward.assert_not_awaited()
            stable.assert_awaited_once()
    finally:
        if (group := await ChatModel.get_by_tid(chat.id)) is not None:
            await BetaModeModel.find(BetaModeModel.chat.id == group.iid).delete()
            await group.delete()
        await BetaModeModel.find(BetaModeModel.chat.id == actor.iid).delete()
        await actor.delete()


@pytest.mark.parametrize("event_type", ("inline_query", "inline_callback", "poll_answer"))
async def test_chatless_updates_follow_the_actors_beta_assignment(
    event_type: Literal["inline_query", "inline_callback", "poll_answer"],
    db_init: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = User(id=7_650_321_001, is_bot=False, first_name="Beta user")
    actor = await ChatModel.upsert_user(user)
    try:
        await BetaModeModel.set_mode(actor.iid, CurrentMode.beta)
        if event_type == "inline_query":
            update = Update(
                update_id=1,
                inline_query=InlineQuery(id="query", from_user=user, query="notes", offset=""),
            )
        elif event_type == "inline_callback":
            update = Update(
                update_id=1,
                callback_query=CallbackQuery(
                    id="callback", chat_instance="instance", from_user=user, inline_message_id="inline-message"
                ),
            )
        else:
            update = Update(
                update_id=2,
                poll_answer=PollAnswer(
                    poll_id="poll",
                    user=user,
                    option_ids=[0],
                    option_persistent_ids=["first"],
                ),
            )
        beta = BetaMiddleware()
        forward = AsyncMock()
        stable = AsyncMock()
        monkeypatch.setattr(beta, "send_request", forward)

        await SaveChatsMiddleware()(
            partial(beta, stable),
            update,
            {"event_from_user": user, "event_chat": None},
        )

        forward.assert_awaited_once()
        stable.assert_not_awaited()
    finally:
        await BetaModeModel.find(BetaModeModel.chat.id == actor.iid).delete()
        await actor.delete()
