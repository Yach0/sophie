from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.telegram.modules.welcomesecurity.handlers.legacy_button import LegacyWSButtonHandler
from src.telegram.shared.actions import RestrictionAction, RestrictionResult


@pytest.mark.asyncio
async def test_legacy_ws_button_allows_join_request_user_without_group_membership(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = SimpleNamespace(text="/start btnwelcomesecuritystart_-100123")
    user_db = SimpleNamespace(iid="user_iid", tid=123)
    group_db = SimpleNamespace(iid="group_iid")
    ws_user = SimpleNamespace(is_join_request=True)
    greetings = SimpleNamespace(welcome_security=SimpleNamespace(enabled=True))
    bot = AsyncMock()
    bot.get_chat_member.return_value = SimpleNamespace(status="member")

    monkeypatch.setattr(
        bot,
        "get_chat_member",
        AsyncMock(return_value=SimpleNamespace(status="member")),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.FederationManageService.get_federation_for_chat",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.ChatModel.get_by_tid",
        AsyncMock(return_value=group_db),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.WSUserModel.is_user",
        AsyncMock(return_value=ws_user),
    )
    get_user_in_group = AsyncMock(return_value=None)
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.UserInGroupModel.get_user_in_group",
        get_user_in_group,
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.is_user_admin",
        AsyncMock(return_value=False),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.GreetingsModel.get_by_chat_iid",
        AsyncMock(return_value=greetings),
    )
    captcha_handle = AsyncMock(return_value=None)
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.CaptchaGetHandler.handle",
        captcha_handle,
    )

    handler = LegacyWSButtonHandler(
        message,
        context=SimpleNamespace(actor=user_db),
        services=SimpleNamespace(bot=bot, redis=object()),
        state=SimpleNamespace(),
    )

    await handler.handle()

    assert get_user_in_group.await_count == 0
    assert captcha_handle.await_count == 1


@pytest.mark.asyncio
async def test_legacy_ws_button_unmutes_admin_user(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reply = AsyncMock(return_value=None)
    message = SimpleNamespace(text="/start btnwelcomesecuritystart_-100123", reply=reply)
    user_db = SimpleNamespace(iid="user_iid", tid=123)
    group_db = SimpleNamespace(iid="group_iid", tid=-100123)
    ws_user = SimpleNamespace(is_join_request=True)
    bot = AsyncMock()

    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.ChatModel.get_by_tid",
        AsyncMock(return_value=group_db),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.WSUserModel.is_user",
        AsyncMock(return_value=ws_user),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.is_user_admin",
        AsyncMock(return_value=True),
    )
    remove_user = AsyncMock(return_value=None)
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.WSUserModel.remove_user",
        remove_user,
    )
    execute_restriction = AsyncMock(
        return_value=RestrictionResult(
            action=RestrictionAction.UNMUTE,
            applied=True,
        )
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.execute_restriction",
        execute_restriction,
    )
    captcha_handle = AsyncMock(return_value=None)
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.CaptchaGetHandler.handle",
        captcha_handle,
    )

    handler = LegacyWSButtonHandler(
        message,
        context=SimpleNamespace(actor=user_db),
        services=SimpleNamespace(bot=bot, redis=object()),
        state=SimpleNamespace(),
    )

    await handler.handle()

    remove_user.assert_awaited_once_with(user_db.iid, group_db.iid)
    execute_restriction.assert_awaited_once_with(
        bot,
        RestrictionAction.UNMUTE,
        group_db.tid,
        user_db.tid,
    )
    assert captcha_handle.await_count == 0
    assert reply.await_count == 1


@pytest.mark.asyncio
async def test_legacy_ws_button_keeps_ws_record_when_admin_unmute_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reply = AsyncMock(return_value=None)
    message = SimpleNamespace(text="/start btnwelcomesecuritystart_-100123", reply=reply)
    user_db = SimpleNamespace(iid="user_iid", tid=123)
    group_db = SimpleNamespace(iid="group_iid", tid=-100123)
    ws_user = SimpleNamespace(is_join_request=True)
    bot = AsyncMock()

    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.ChatModel.get_by_tid",
        AsyncMock(return_value=group_db),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.WSUserModel.is_user",
        AsyncMock(return_value=ws_user),
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.is_user_admin",
        AsyncMock(return_value=True),
    )
    remove_user = AsyncMock(return_value=None)
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.WSUserModel.remove_user",
        remove_user,
    )
    execute_restriction = AsyncMock(
        return_value=RestrictionResult(
            action=RestrictionAction.UNMUTE,
            applied=False,
        )
    )
    monkeypatch.setattr(
        "src.telegram.modules.welcomesecurity.handlers.legacy_button.execute_restriction",
        execute_restriction,
    )

    handler = LegacyWSButtonHandler(
        message,
        context=SimpleNamespace(actor=user_db),
        services=SimpleNamespace(bot=bot, redis=object()),
        state=SimpleNamespace(),
    )

    await handler.handle()

    # Unmute failed, so the WS record must survive to allow a retry.
    execute_restriction.assert_awaited_once_with(
        bot,
        RestrictionAction.UNMUTE,
        group_db.tid,
        user_db.tid,
    )
    assert remove_user.await_count == 0
    assert reply.await_count == 1
