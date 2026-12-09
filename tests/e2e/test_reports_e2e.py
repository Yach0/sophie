"""End-to-end tests for /report (and the @admin alias)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import BanChatMember
from aiogram.types import Chat, InlineKeyboardMarkup, Message, Update, User
from aiogram_test_framework import TestClient
from aiogram_test_framework.factories import MessageFactory
from aiogram_test_framework.types import CapturedRequest, RequestType

from sophie_bot.db.models import ChatModel, WarnModel
from tests.e2e.helpers import (
    create_test_user_and_group,
    grant_admin,
    grant_bot_admin,
    next_message_id,
    next_user_id,
    send_reply_command,
    set_feature,
)


async def _group_with_reporter(test_client: TestClient, *, supergroup: bool = True) -> tuple[Chat, User, User, User]:
    """A group with one admin, a reporter and an offender (both plain members)."""
    admin, group, _model = await create_test_user_and_group(test_client, first_name="Boss", group_title="Report Group")
    if supergroup:
        group = group.model_copy(update={"type": "supergroup"})
    await grant_admin(group.id, admin.id)

    reporter = test_client.create_user(user_id=next_user_id(), first_name="Reporter", username="reporter")
    offender = test_client.create_user(user_id=next_user_id(), first_name="Offender", username="offender")
    await test_client.send_message(text="init", from_user=reporter.user, chat=group)
    await test_client.send_message(text="init", from_user=offender.user, chat=group)
    return group, reporter.user, offender.user, admin


async def _send_report(
    test_client: TestClient, group: Chat, reporter: User, offender: User
) -> tuple[CapturedRequest, Message]:
    offending = MessageFactory.create(text="rule-breaking message", from_user=offender, chat=group)
    requests = await send_reply_command(
        test_client, command="report", from_user=reporter, group=group, replied=offending
    )
    report = next(request for request in requests if "has been reported" in (request.text or ""))
    return report, offending


async def _report_with_buttons(test_client: TestClient, group: Chat, reporter: User, offender: User) -> Message:
    report, offending = await _send_report(test_client, group, reporter, offender)
    markup = InlineKeyboardMarkup.model_validate(report.reply_markup)
    assert [button.text for button in markup.inline_keyboard[0]] == ["Warn", "Mute", "Ban"]
    assert report.params["reply_parameters"]["message_id"] == offending.message_id
    return MessageFactory.create(
        text=report.text or "",
        from_user=User(id=test_client.bot.id, is_bot=True, first_name="Sophie"),
        chat=group,
        reply_to_message=offending,
        reply_markup=markup,
    )


def _button_data(report: Message, label: str) -> str:
    assert report.reply_markup
    button = next(button for button in report.reply_markup.inline_keyboard[0] if button.text == label)
    assert button.callback_data
    return button.callback_data


@pytest.mark.asyncio
async def test_report_notifies_the_chat(test_client: TestClient) -> None:
    group, reporter, offender, _admin = await _group_with_reporter(test_client)
    await _report_with_buttons(test_client, group, reporter, offender)


@pytest.mark.asyncio
async def test_basic_group_report_offers_warn_and_ban(test_client: TestClient) -> None:
    group, reporter, offender, _admin = await _group_with_reporter(test_client, supergroup=False)
    report, _offending = await _send_report(test_client, group, reporter, offender)

    markup = InlineKeyboardMarkup.model_validate(report.reply_markup)
    assert [button.text for button in markup.inline_keyboard[0]] == ["Warn", "Ban"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("label", "request_type"),
    [("Warn", None), ("Mute", RequestType.RESTRICT_CHAT_MEMBER), ("Ban", RequestType.BAN_CHAT_MEMBER)],
)
async def test_report_admin_can_moderate_once(
    test_client: TestClient, label: str, request_type: RequestType | None
) -> None:
    group, reporter, offender, admin = await _group_with_reporter(test_client)
    await grant_bot_admin(group.id)
    report = await _report_with_buttons(test_client, group, reporter, offender)

    requests = await test_client.send_callback(_button_data(report, label), from_user=admin, message=report)

    assert any(request.request_type == RequestType.EDIT_MESSAGE_REPLY_MARKUP for request in requests)
    if request_type:
        restriction = next(request for request in requests if request.request_type == request_type)
        assert restriction.chat_id == group.id
        assert restriction.params["user_id"] == offender.id
        assert restriction.params.get("until_date") is None
    else:
        warn = await WarnModel.find_one()
        assert warn is not None
        target = await ChatModel.get_by_tid(offender.id)
        moderator = await ChatModel.get_by_tid(admin.id)
        assert target is not None and moderator is not None
        assert warn.user.ref.id == target.iid
        assert warn.admin.ref.id == moderator.iid

    replay = await test_client.send_callback(_button_data(report, "Warn"), from_user=admin, message=report)

    assert any("already been claimed" in (request.text or "") for request in replay)
    assert await WarnModel.find_all().count() == (0 if request_type else 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["member", "limited_admin", "unprivileged_bot", "promoted_target"])
async def test_report_ban_requires_permissions_and_an_eligible_target(test_client: TestClient, role: str) -> None:
    group, reporter, offender, admin = await _group_with_reporter(test_client)
    await grant_bot_admin(group.id, can_restrict_members=role != "unprivileged_bot")
    report = await _report_with_buttons(test_client, group, reporter, offender)
    if role == "limited_admin":
        await grant_admin(group.id, reporter.id, can_restrict_members=False)
    if role == "promoted_target":
        await grant_admin(group.id, offender.id)
    actor = reporter if role in {"member", "limited_admin"} else admin

    requests = await test_client.send_callback(_button_data(report, "Ban"), from_user=actor, message=report)

    assert any(
        request.request_type == RequestType.ANSWER_CALLBACK_QUERY and request.params.get("show_alert")
        for request in requests
    )
    assert not any(
        request.request_type in {RequestType.BAN_CHAT_MEMBER, RequestType.EDIT_MESSAGE_REPLY_MARKUP}
        for request in requests
    )


@pytest.mark.asyncio
async def test_report_action_can_be_retried_after_telegram_rejects_it(
    test_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    group, reporter, offender, admin = await _group_with_reporter(test_client)
    await grant_bot_admin(group.id)
    report = await _report_with_buttons(test_client, group, reporter, offender)
    ban_data = _button_data(report, "Ban")
    rejection = TelegramBadRequest(method=BanChatMember(chat_id=group.id, user_id=offender.id), message="denied")

    with monkeypatch.context() as patch:
        patch.setattr(test_client.bot, "ban_chat_member", AsyncMock(side_effect=rejection))
        requests = await test_client.send_callback(ban_data, from_user=admin, message=report)

    assert any("Could not apply the moderation action" in (request.text or "") for request in requests)
    assert not any(request.request_type == RequestType.EDIT_MESSAGE_REPLY_MARKUP for request in requests)

    retry = await test_client.send_callback(ban_data, from_user=admin, message=report)
    assert any(request.request_type == RequestType.BAN_CHAT_MEMBER for request in retry)
    assert any(request.request_type == RequestType.EDIT_MESSAGE_REPLY_MARKUP for request in retry)


@pytest.mark.asyncio
async def test_report_moderation_can_be_disabled(test_client: TestClient) -> None:
    group, reporter, offender, admin = await _group_with_reporter(test_client)
    await grant_bot_admin(group.id)
    existing_report = await _report_with_buttons(test_client, group, reporter, offender)
    await set_feature(test_client, "report_moderation", False)

    report, _offending = await _send_report(test_client, group, reporter, offender)
    assert report.reply_markup is None

    requests = await test_client.send_callback(
        _button_data(existing_report, "Ban"), from_user=admin, message=existing_report
    )
    assert any("feature is currently disabled" in (request.text or "") for request in requests)
    assert not any(request.request_type == RequestType.BAN_CHAT_MEMBER for request in requests)


@pytest.mark.asyncio
async def test_report_needs_a_reply(test_client: TestClient) -> None:
    group, reporter, _offender, _admin = await _group_with_reporter(test_client)

    requests = await test_client.send_command(command="report", from_user=reporter, chat=group)

    assert any("reply to a message" in (request.text or "").lower() for request in requests)


@pytest.mark.asyncio
async def test_admin_reporting_is_told_they_dont_need_to(test_client: TestClient) -> None:
    group, _reporter, offender, _admin = await _group_with_reporter(test_client)
    admin = test_client.create_user(user_id=next_user_id(), first_name="ReporterAdmin", username="reporter_admin")
    await test_client.send_message(text="init", from_user=admin.user, chat=group)
    await grant_admin(group.id, admin.user.id)
    offending = MessageFactory.create(text="something", from_user=offender, chat=group)

    requests = await send_reply_command(
        test_client, command="report", from_user=admin.user, group=group, replied=offending
    )

    assert any("don't need to report" in (request.text or "").lower() for request in requests)


@pytest.mark.asyncio
async def test_cannot_report_an_admin(test_client: TestClient) -> None:
    group, reporter, _offender, _admin = await _group_with_reporter(test_client)
    target_admin = test_client.create_user(user_id=next_user_id(), first_name="TargetAdmin", username="target_admin")
    await test_client.send_message(text="init", from_user=target_admin.user, chat=group)
    await grant_admin(group.id, target_admin.user.id)
    admin_message = MessageFactory.create(text="admin message", from_user=target_admin.user, chat=group)

    requests = await send_reply_command(
        test_client, command="report", from_user=reporter, group=group, replied=admin_message
    )

    assert any("cannot report an admin" in (request.text or "").lower() for request in requests)


@pytest.mark.asyncio
async def test_at_admin_alias_reports(test_client: TestClient) -> None:
    group, reporter, offender, _admin = await _group_with_reporter(test_client)
    offending = MessageFactory.create(text="spam", from_user=offender, chat=group)
    trigger = MessageFactory.create(text="@admin", from_user=reporter, chat=group, reply_to_message=offending)

    start = len(test_client.capture)
    await test_client.dispatcher.feed_update(
        bot=test_client.bot, update=Update(update_id=next_message_id(), message=trigger)
    )
    requests = test_client.capture.all_requests[start:]

    assert any("has been reported" in (request.text or "").lower() for request in requests)
