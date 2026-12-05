from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.dispatcher.event.bases import SkipHandler
from beanie import PydanticObjectId

from src.telegram.modules.greetings.middlewares.new_user import NewUserMiddleware
from src.telegram.modules.welcomesecurity.middlewares.lock_muted_users import LockMutedUsers
from src.telegram.modules.welcomesecurity.schedules.kick_unpassed_users import KickUnpassedUsers


@pytest.mark.asyncio
async def test_new_user_middleware_falls_back_to_regular_welcome_when_captcha_flag_disabled(
    monkeypatch: pytest.MonkeyPatch,
    test_services: object,
) -> None:
    middleware = NewUserMiddleware()
    chat_iid = PydanticObjectId()
    user_iid = PydanticObjectId()
    event = SimpleNamespace(
        new_chat_members=[SimpleNamespace(id=123, is_bot=False)],
        from_user=SimpleNamespace(id=123),
        chat=SimpleNamespace(id=-100123, join_by_request=False),
        date=None,
        message_id=77,
    )
    chat_db = SimpleNamespace(iid=chat_iid, tid=event.chat.id)
    new_users = [SimpleNamespace(iid=user_iid, tid=123, is_bot=False)]
    greetings = SimpleNamespace(
        welcome_disabled=False,
        welcome_security=SimpleNamespace(enabled=True),
        note=SimpleNamespace(text="Welcome"),
        clean_service=None,
        clean_welcome=None,
        welcome_mute=None,
    )
    send_welcome = AsyncMock(return_value=SimpleNamespace(message_id=501))
    captcha_handler = AsyncMock()
    handler = AsyncMock()

    monkeypatch.setattr(
        "src.telegram.modules.greetings.middlewares.new_user.NewUserMiddleware.is_join_request",
        AsyncMock(return_value=False),
    )
    monkeypatch.setattr("src.telegram.modules.greetings.middlewares.new_user.Message", SimpleNamespace)
    monkeypatch.setattr(
        "src.telegram.modules.greetings.middlewares.new_user.GreetingsModel.get_by_chat_iid",
        AsyncMock(return_value=greetings),
    )
    monkeypatch.setattr(
        "src.telegram.modules.greetings.middlewares.new_user.RulesModel.get_rules",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "src.telegram.modules.greetings.middlewares.new_user.is_user_admin",
        AsyncMock(return_value=False),
    )
    monkeypatch.setattr(
        "src.telegram.modules.greetings.middlewares.new_user.is_enabled",
        AsyncMock(return_value=False),
    )
    monkeypatch.setattr("src.telegram.modules.greetings.middlewares.new_user.send_welcome", send_welcome)
    monkeypatch.setattr(
        "src.telegram.modules.greetings.middlewares.new_user.NewUserMiddleware.on_captcha", captcha_handler
    )

    with pytest.raises(SkipHandler):
        await middleware(
            handler,
            event,
            {
                "context": SimpleNamespace(
                    event_chat=chat_db,
                    antispam_removed_joiners=frozenset(),
                    actor=new_users[0],
                    user_in_group=None,
                ),
                "services": test_services,
                "new_users": new_users,
            },
        )

    send_welcome.assert_awaited_once()
    captcha_handler.assert_not_awaited()
    handler.assert_not_awaited()


@pytest.mark.asyncio
async def test_lock_muted_users_skips_enforcement_when_captcha_flag_disabled(
    monkeypatch: pytest.MonkeyPatch,
    test_services: object,
) -> None:
    middleware = LockMutedUsers()
    handler = AsyncMock(return_value="ok")
    event = SimpleNamespace(
        from_user=SimpleNamespace(id=123),
        chat=SimpleNamespace(type="supergroup"),
    )

    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.middlewares.lock_muted_users.is_enabled",
        AsyncMock(return_value=False),
    )
    monkeypatch.setattr("src.telegram.modules.welcomesecurity.middlewares.lock_muted_users.Message", SimpleNamespace)

    result = await middleware(
        handler,
        event,
        {
            "context": SimpleNamespace(
                event_chat=SimpleNamespace(
                    tid=-100123,
                    iid=PydanticObjectId(),
                ),
                actor=SimpleNamespace(
                    tid=123,
                    iid=PydanticObjectId(),
                ),
            ),
            "services": test_services,
        },
    )

    assert result == "ok"
    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_kick_unpassed_users_handle_skips_when_autokick_flag_disabled(
    monkeypatch: pytest.MonkeyPatch,
    test_services: object,
) -> None:
    schedule = KickUnpassedUsers(test_services)
    user_iid = PydanticObjectId()
    group_iid = PydanticObjectId()
    user = SimpleNamespace(tid=123)
    group = SimpleNamespace(tid=-100123)
    ws_user = SimpleNamespace(
        id=PydanticObjectId(),
        passed=False,
        user=SimpleNamespace(ref=SimpleNamespace(id=user_iid)),
        group=SimpleNamespace(ref=SimpleNamespace(id=group_iid)),
        delete=AsyncMock(),
    )

    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.schedules.kick_unpassed_users.ChatModel.get_by_iid",
        AsyncMock(side_effect=[user, group]),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.schedules.kick_unpassed_users.is_enabled",
        AsyncMock(return_value=False),
    )

    await schedule.process_user(ws_user)

    ws_user.delete.assert_not_awaited()
