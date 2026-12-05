from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.types import Message

from src.telegram.modules.greetings.middlewares.new_user import NewUserMiddleware


def _chat(tid: int, iid: str) -> SimpleNamespace:
    return SimpleNamespace(tid=tid, iid=iid, is_bot=False)


async def _run_on_captcha(muted: list[bool], new_users: list[SimpleNamespace]):
    chat_db = _chat(-100123, "chat-iid")
    message = SimpleNamespace(
        chat=SimpleNamespace(id=-100123), message_id=1, message_thread_id=None, from_user=None, new_chat_members=[]
    )
    services = SimpleNamespace(
        bot=object(),
        redis=object(),
    )

    with (
        patch("src.telegram.modules.greetings.middlewares.new_user.pending_user_lock", return_value=AsyncMock()),
        patch("src.telegram.modules.greetings.middlewares.new_user.is_current_session", AsyncMock(return_value=True)),
        patch(
            "src.telegram.modules.greetings.middlewares.new_user.WSUserModel.is_user",
            AsyncMock(
                return_value=SimpleNamespace(
                    passed=False, membership_join_message_id=1, remember_cleanup_messages=AsyncMock()
                )
            ),
        ),
        patch(
            "src.telegram.modules.greetings.middlewares.new_user.ws_on_new_users_mute",
            AsyncMock(return_value=muted),
        ),
        patch(
            "src.telegram.modules.greetings.middlewares.new_user.send_welcome",
            AsyncMock(return_value=SimpleNamespace(message_id=42)),
        ) as send_welcome,
    ):
        await NewUserMiddleware.on_captcha(
            message,
            SimpleNamespace(security_note=None),
            chat_db,
            new_users,
            SimpleNamespace(id=1),
            cleanservice_enabled=False,
            chat_rules=None,
            services=services,
        )

    return send_welcome


@pytest.mark.asyncio
async def test_ephemeral_prompt_goes_to_every_new_member() -> None:
    users = [_chat(1, "u1"), _chat(2, "u2")]

    send_welcome = await _run_on_captcha(muted=[True, True], new_users=users)

    receivers = [call.kwargs["receiver_user_id"] for call in send_welcome.await_args_list]
    assert receivers == [1, 2]


@pytest.mark.asyncio
async def test_ephemeral_prompt_skips_members_that_were_not_muted() -> None:
    users = [_chat(1, "u1"), _chat(2, "u2")]

    send_welcome = await _run_on_captcha(muted=[False, True], new_users=users)

    assert [call.kwargs["receiver_user_id"] for call in send_welcome.await_args_list] == [2]


def _member(user_id: int, is_bot: bool = False) -> SimpleNamespace:
    return SimpleNamespace(id=user_id, is_bot=is_bot)


async def _run_welcome(members: list[SimpleNamespace]):
    chat_db = _chat(-100123, "chat-iid")
    # The middleware only acts on a real Message, so construct one without validating it.
    event = Message.model_construct(
        chat=SimpleNamespace(id=-100123, join_by_request=False),
        message_id=1,
        message_thread_id=None,
        from_user=SimpleNamespace(id=999),
        new_chat_members=members,
        date=datetime.now(UTC),
    )
    greetings = SimpleNamespace(
        note=None,
        welcome_disabled=False,
        welcome_security=None,
        welcome_mute=None,
        clean_service=None,
        clean_welcome=None,
    )
    new_users = [_chat(member.id, f"u{member.id}") for member in members]
    for chat_model, member in zip(new_users, members):
        chat_model.is_bot = member.is_bot

    with (
        patch("src.telegram.modules.greetings.middlewares.new_user.is_enabled", AsyncMock(return_value=False)),
        patch("src.telegram.modules.greetings.middlewares.new_user.is_user_admin", AsyncMock(return_value=False)),
        patch(
            "src.telegram.modules.greetings.middlewares.new_user.GreetingsModel.get_by_chat_iid",
            AsyncMock(return_value=greetings),
        ),
        patch("src.telegram.modules.greetings.middlewares.new_user.RulesModel.get_rules", AsyncMock(return_value=None)),
        patch(
            "src.telegram.modules.greetings.middlewares.new_user.NewUserMiddleware.is_join_request",
            AsyncMock(return_value=False),
        ),
        patch("src.telegram.modules.greetings.middlewares.new_user.NewUserMiddleware.cleanup", AsyncMock()) as cleanup,
        patch(
            "src.telegram.modules.greetings.middlewares.new_user.send_welcome",
            AsyncMock(return_value=SimpleNamespace(message_id=42)),
        ) as send_welcome,
        pytest.raises(SkipHandler),
    ):
        await NewUserMiddleware()(
            AsyncMock(),
            event,
            {
                "context": SimpleNamespace(event_chat=chat_db, antispam_removed_joiners=frozenset()),
                "new_users": new_users,
                "services": SimpleNamespace(
                    bot=object(),
                    redis=object(),
                ),
            },
        )

    return send_welcome, cleanup


@pytest.mark.asyncio
async def test_ephemeral_welcome_greets_every_human_member_separately() -> None:
    send_welcome, cleanup = await _run_welcome(members=[_member(1), _member(2), _member(3, is_bot=True)])

    calls = send_welcome.await_args_list
    assert [call.kwargs["receiver_user_id"] for call in calls] == [1, 2]
    # Each greeting is filled for the member who receives it, not for whoever joined first.
    assert [call.kwargs["user"].id for call in calls] == [1, 2]
    # Nothing is in the chat, so the clean-welcome cleanup is given no message to track.
    assert cleanup.await_args.args[2] is None
