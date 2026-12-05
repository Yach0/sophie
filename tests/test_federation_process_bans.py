"""Unit tests for the deferred federation task scheduler.

These cover the invariant that matters most operationally: a deferred federation task must
never leave the user's message hanging on "Propagating across the federation…". Every path
out of the scheduler either edits the reply with a result or reports the failure.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Chat, User

from sophie_bot.constants import FEDERATION_EXPORT_TTL_DAYS, FEDERATION_TASK_STALE_AFTER_MINUTES
from sophie_bot.db.models.chat import ChatModel, UserInGroupModel
from sophie_bot.db.models.federations import Federation, FederationBan, FederationTask
from sophie_bot.db.models.federations_enums import FederationTaskType, TaskStatus
from src.telegram.modules.federations.schedules.cleanup_tasks import CleanupOldTasks
from src.telegram.modules.federations.schedules.process_bans import ProcessFederationBans
from src.telegram.modules.federations.utils.task_failure import build_task_failed_doc
from src.telegram.modules.utils_.telegram_exceptions import MSG_TO_EDIT_NOT_FOUND
from src.telegram.services.application import ApplicationServices

BANNER_TID = 900_001
TARGET_TID = 900_002
REPLY_CHAT_TID = -100_900_003
REPLY_MESSAGE_ID = 4242


@pytest.fixture(autouse=True)
async def reset_federations(db_init: object) -> None:
    """Keep chat totals independent in the session-scoped mock database."""
    await Federation.delete_all()


async def _make_user(tid: int, name: str) -> ChatModel:
    """Create a user the way production does, then read it back.

    ChatModel declares both `id` and `iid` against the `_id` alias, so a freshly built
    instance carries an `iid` that diverges from the `_id` it is actually stored under.
    Only a model read back from Mongo has `iid == _id`, which is what Link refs resolve
    against - build one by hand and every `Link` to it silently fails to fetch.
    """
    await ChatModel.upsert_user(User(id=tid, is_bot=False, first_name=name))
    user = await ChatModel.get_by_tid(tid)
    assert user is not None
    return user


async def _make_group(tid: int, title: str) -> ChatModel:
    await ChatModel.upsert_group(Chat(id=tid, type="supergroup", title=title))
    group = await ChatModel.get_by_tid(tid)
    assert group is not None
    return group


async def _make_ban_task(
    monkeypatch: pytest.MonkeyPatch,
    test_services: object,
    *,
    banned_count: int = 2,
    propagation_error: Exception | None = None,
    mock_propagation: bool = True,
    mock_lazy_bans: bool = True,
) -> tuple[FederationTask, AsyncMock]:
    """Build a ready-to-run BAN task with the federation side-effects mocked out."""
    banner = await _make_user(BANNER_TID, "yachu")
    await _make_user(TARGET_TID, "nikolia")
    chat = await _make_group(REPLY_CHAT_TID, "Test Group")

    federation = Federation(fed_name="OrangeFoxFed", fed_id="fed-1", creator=banner.iid, chats=[chat])
    await federation.insert()

    ban = FederationBan(fed_id="fed-1", user_id=TARGET_TID, time=datetime.now(UTC), by=banner.iid)
    await ban.insert()

    ban_in_chats = (
        AsyncMock(side_effect=propagation_error) if propagation_error else AsyncMock(return_value=banned_count)
    )
    if mock_propagation:
        monkeypatch.setattr(
            "src.telegram.modules.federations.schedules.process_bans.FederationBanService.ban_user_in_federation_chats",
            ban_in_chats,
        )
    if mock_lazy_bans:
        monkeypatch.setattr(
            "src.telegram.modules.federations.schedules.process_bans.FederationBanService."
            "lazy_ban_in_subscribing_federations",
            AsyncMock(return_value=[]),
        )
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationManageService.post_federation_log",
        AsyncMock(),
    )

    edit_message = AsyncMock()
    monkeypatch.setattr(
        test_services.bot,
        "edit_message_text",
        edit_message,
    )

    task = FederationTask(
        fed_id="fed-1",
        task_type=FederationTaskType.BAN,
        target_user_id=TARGET_TID,
        user=banner.iid,
        chat=chat.iid,
        current_chat_iid=chat.iid,
        reply_chat_id=REPLY_CHAT_TID,
        reply_message_id=REPLY_MESSAGE_ID,
        reason="cryptoscam",
        ban_id=ban.id,
        created_at=datetime.now(UTC),
    )
    await task.insert()
    return task, edit_message


def _edited_text(edit_message: AsyncMock) -> str:
    assert edit_message.await_count == 1, "the queued reply must be edited exactly once"
    return edit_message.await_args.args[0]


@pytest.mark.asyncio
async def test_ban_task_edits_reply_with_banner_name(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """Regression: ChatModel exposes first_name_or_title, not first_name.

    Reading `.first_name` raised AttributeError before propagation even started, so every
    ban task failed and the reply never reached a result.
    """
    task, edit_message = await _make_ban_task(monkeypatch, banned_count=2, test_services=test_services)

    await ProcessFederationBans(test_services).handle()

    text = _edited_text(edit_message)
    assert "yachu" in text, "the banner's display name must survive into the final reply"
    assert "nikolia" in text
    assert "Propagating" not in text, "the reply must leave the in-progress state"

    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.COMPLETED
    assert reloaded.banned_count == 2


@pytest.mark.asyncio
async def test_ban_task_restricts_present_users_in_subscribed_federation(
    db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object
) -> None:
    """A lazy ban restricts a present user and persists the subscriber ban chat."""
    task, _edit_message = await _make_ban_task(
        monkeypatch,
        test_services=test_services,
        mock_propagation=False,
        mock_lazy_bans=False,
    )
    origin_federation = await Federation.find_one(Federation.fed_id == task.fed_id)
    subscriber_chat = await _make_group(-100_900_004, "Subscriber Group")
    target_user = await ChatModel.get_by_tid(TARGET_TID)
    assert origin_federation is not None
    assert target_user is not None

    subscribing_federation = Federation(
        fed_name="SubscriberFed",
        fed_id="fed-subscriber",
        creator=origin_federation.creator,
        chats=[subscriber_chat],
        subscribed=[origin_federation.fed_id],
    )
    await subscribing_federation.insert()
    await UserInGroupModel(
        user=target_user,
        group=subscriber_chat,
        last_saw=target_user.last_saw,
    ).insert()

    await ProcessFederationBans(test_services).handle()

    subscriber_ban = await FederationBan.find_one(
        FederationBan.fed_id == subscribing_federation.fed_id,
        FederationBan.user_id == TARGET_TID,
    )
    assert subscriber_ban is not None
    assert subscriber_ban.origin_fed == origin_federation.fed_id
    assert [chat.to_ref().id for chat in subscriber_ban.banned_chats] == [subscriber_chat.iid]
    assert test_services.bot.ban_chat_member.await_args_list == [
        ((REPLY_CHAT_TID, TARGET_TID), {"until_date": None}),
        ((subscriber_chat.tid, TARGET_TID), {"until_date": None}),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("direct_count", [0, 1, 2])
async def test_ban_task_reports_successful_subscriber_chat_count_in_reply_and_log(
    db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object, direct_count: int
) -> None:
    task, edit_message = await _make_ban_task(monkeypatch, test_services=test_services, banned_count=2)
    origin_federation = await Federation.find_one(Federation.fed_id == task.fed_id)
    assert origin_federation is not None
    for chat_number in range(1, 8):
        origin_chat = await _make_group(REPLY_CHAT_TID - chat_number, f"Origin Group {chat_number}")
        origin_federation.chats.append(origin_chat)
    await origin_federation.save()

    first_subscriber_federation = Mock(fed_id="fed-subscriber-1", fed_name="SubscriberFed1")
    first_subscriber_ban = Mock()
    second_subscriber_federation = Mock(fed_id="fed-subscriber-2", fed_name="SubscriberFed2")
    second_subscriber_ban = Mock()
    ban_in_chats = AsyncMock(side_effect=[direct_count, 2, 1])
    lazy_ban = AsyncMock(
        return_value=[
            (first_subscriber_federation, first_subscriber_ban),
            (second_subscriber_federation, second_subscriber_ban),
        ]
    )
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationBanService.ban_user_in_federation_chats",
        ban_in_chats,
    )
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationBanService."
        "lazy_ban_in_subscribing_federations",
        lazy_ban,
    )
    post_log = AsyncMock()
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationManageService.post_federation_log",
        post_log,
    )

    await ProcessFederationBans(test_services).handle()

    reply_text = _edited_text(edit_message)
    log_text = post_log.await_args.args[1]
    for rendered in (reply_text, log_text):
        assert f"User banned in {direct_count} out of 8 chats in the federation" in rendered
        assert "User banned in 3 chats in subscribed federations" in rendered
        assert "Subscribed federations" not in rendered
        assert f"(<code>{TARGET_TID}</code>)" in rendered
    assert "fed-1" not in reply_text
    assert "#FedBan" not in reply_text
    assert reply_text.splitlines()[0] == "<b>[🏛 User Banned from Federation]</b>"
    assert log_text.splitlines()[0] == "<b>[🏛 User Banned from Federation #FedBan]</b>"
    assert log_text.count("#FedBan") == 1
    assert "OrangeFoxFed (fed-1)" in log_text
    assert ban_in_chats.await_count == 3
    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.banned_count == direct_count
    assert reloaded.lazy_ban_count == 2


@pytest.mark.asyncio
async def test_ban_task_reports_zero_successful_subscriber_chats(
    db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object
) -> None:
    _task, edit_message = await _make_ban_task(monkeypatch, test_services=test_services, banned_count=2)
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationBanService.ban_user_in_federation_chats",
        AsyncMock(side_effect=[2, 0]),
    )
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationBanService."
        "lazy_ban_in_subscribing_federations",
        AsyncMock(return_value=[(Mock(), Mock())]),
    )
    post_log = AsyncMock()
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationManageService.post_federation_log",
        post_log,
    )

    await ProcessFederationBans(test_services).handle()

    reply_text = _edited_text(edit_message)
    assert "User banned in 0 chats in subscribed federations" in reply_text
    assert "User banned in 0 chats in subscribed federations" in post_log.await_args.args[1]


@pytest.mark.asyncio
async def test_silent_ban_deletes_reply_only_after_final_edit(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """The in-progress reply must survive until propagation edits it with the result."""
    task, edit_message = await _make_ban_task(monkeypatch, banned_count=0, test_services=test_services)
    task.silent = True
    await task.save()

    schedule_deletion = Mock()
    monkeypatch.setattr(
        test_services.deletions,
        "schedule",
        schedule_deletion,
    )

    await ProcessFederationBans(test_services).handle()

    assert "Propagating" not in _edited_text(edit_message)
    schedule_deletion.assert_called_once_with(REPLY_CHAT_TID, [REPLY_MESSAGE_ID])


@pytest.mark.asyncio
async def test_deleted_progress_reply_is_not_resent(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    task, edit_message = await _make_ban_task(monkeypatch, test_services=test_services)
    edit_message.side_effect = TelegramBadRequest(method=None, message=MSG_TO_EDIT_NOT_FOUND)  # type: ignore[arg-type]
    send_message = AsyncMock(return_value=Mock(message_id=4343))
    monkeypatch.setattr(
        test_services.bot,
        "send_message",
        send_message,
    )

    await ProcessFederationBans(test_services).handle()

    send_message.assert_not_awaited()
    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.COMPLETED
    assert reloaded.reply_message_id == REPLY_MESSAGE_ID



@pytest.mark.asyncio
@pytest.mark.parametrize("edit_error", [MSG_TO_EDIT_NOT_FOUND, "Bad Request: can't parse entities"])
async def test_successful_ban_survives_final_reply_bad_request(
    db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: ApplicationServices, edit_error: str
) -> None:
    """Reply delivery errors must not undo propagation or skip the federation log."""
    task, edit_message = await _make_ban_task(
        monkeypatch, test_services=test_services, mock_propagation=False
    )
    ban_chat_member = AsyncMock(return_value=True)
    monkeypatch.setattr(test_services.bot, "ban_chat_member", ban_chat_member)
    edit_message.side_effect = TelegramBadRequest(method=None, message=edit_error)  # type: ignore[arg-type]
    send_message = AsyncMock()
    monkeypatch.setattr(test_services.bot, "send_message", send_message)
    post_log = AsyncMock()
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationManageService.post_federation_log",
        post_log,
    )

    await ProcessFederationBans(test_services).handle()

    ban_chat_member.assert_awaited_once_with(REPLY_CHAT_TID, TARGET_TID, until_date=None)
    ban = await FederationBan.get(task.ban_id)
    assert ban is not None
    assert [chat.to_ref().id for chat in ban.banned_chats] == [task.current_chat_iid]
    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.COMPLETED
    assert reloaded.banned_count == 1
    assert reloaded.error_message is None
    assert reloaded.reply_message_id == REPLY_MESSAGE_ID
    assert edit_message.await_count == 1
    send_message.assert_not_awaited()
    assert post_log.await_count == 1
    log_text = post_log.await_args.args[1]
    assert f'tg://user?id={BANNER_TID}' in log_text
    assert f'tg://user?id={TARGET_TID}' in log_text

@pytest.mark.asyncio
async def test_anonymous_banner_is_hidden_in_reply_but_kept_in_log(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """An anonymous admin's identity is hidden in the public reply but preserved in the fed log.

    The scheduler rebuilds and edits the public reply, so the anonymisation must survive that
    edit; the fed-channel log must still name the real admin for accountability.
    """
    task, edit_message = await _make_ban_task(monkeypatch, banned_count=2, test_services=test_services)
    task.banner_anonymous = True
    await task.save()

    post_log = AsyncMock()
    monkeypatch.setattr(
        "src.telegram.modules.federations.schedules.process_bans.FederationManageService.post_federation_log",
        post_log,
    )

    await ProcessFederationBans(test_services).handle()

    reply_text = _edited_text(edit_message)
    assert "Anonymous admin" in reply_text, "the public reply must anonymise the banner"
    assert "yachu" not in reply_text, "the real admin name must not leak into the public reply"

    assert post_log.await_count == 1, "the fed log must still be posted"
    log_text = post_log.await_args.args[1]
    assert "yachu" in log_text, "the fed log must keep the real banner name for accountability"


@pytest.mark.asyncio
async def test_ban_task_for_unknown_target_still_reaches_a_result(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """A target Sophie has never seen (e.g. /fban by raw ID) has no ChatModel.

    Gating the edit on that lookup marked the task COMPLETED while silently leaving the
    reply on "Propagating…" forever - no edit, no log, no error.
    """
    task, edit_message = await _make_ban_task(monkeypatch, banned_count=0, test_services=test_services)
    unknown_tid = 900_099
    task.target_user_id = unknown_tid
    await task.save()
    assert await ChatModel.get_by_tid(unknown_tid) is None

    await ProcessFederationBans(test_services).handle()

    text = _edited_text(edit_message)
    assert "Propagating" not in text, "the reply must reach a result even for an unknown user"

    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.COMPLETED


@pytest.mark.asyncio
async def test_ban_task_with_unresolvable_banner_is_failed_not_silently_completed(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """If the banner's record is gone, report a failure rather than completing silently."""
    task, edit_message = await _make_ban_task(monkeypatch, test_services=test_services)
    await ChatModel.find_one(ChatModel.tid == BANNER_TID).delete()

    await ProcessFederationBans(test_services).handle()

    text = _edited_text(edit_message)
    assert "❌" in text

    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.FAILED


@pytest.mark.asyncio
async def test_orphan_with_no_started_at_is_still_reaped(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """A PROCESSING task with no started_at must not become immortal.

    Mongo's $lt is type-bracketed and never matches null, so this needs the created_at
    fallback to be reaped at all.
    """
    task, edit_message = await _make_ban_task(monkeypatch, test_services=test_services)
    task.status = TaskStatus.PROCESSING
    task.started_at = None
    task.created_at = datetime.now(UTC) - timedelta(minutes=FEDERATION_TASK_STALE_AFTER_MINUTES + 1)
    await task.save()

    await CleanupOldTasks(test_services).handle()

    assert "❌" in _edited_text(edit_message)
    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.FAILED


@pytest.mark.asyncio
async def test_failed_ban_task_reports_failure_and_is_marked_failed(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """A crash mid-propagation must reach the user, not leave the reply on "Propagating…"."""
    task, edit_message = await _make_ban_task(monkeypatch, propagation_error=RuntimeError("telegram exploded"), test_services=test_services)

    await ProcessFederationBans(test_services).handle()

    text = _edited_text(edit_message)
    assert "❌" in text
    assert "telegram exploded" in text, "the underlying error must be surfaced"

    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.FAILED
    assert reloaded.error_message == "telegram exploded"


@pytest.mark.asyncio
async def test_handle_does_not_pick_up_failed_tasks(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """FAILED is terminal - a failed task must not be retried on every 10s tick."""
    _task, edit_message = await _make_ban_task(monkeypatch, propagation_error=RuntimeError("boom"), test_services=test_services)

    await ProcessFederationBans(test_services).handle()
    assert edit_message.await_count == 1

    await ProcessFederationBans(test_services).handle()
    assert edit_message.await_count == 1, "a FAILED task must not be picked up again"


@pytest.mark.asyncio
async def test_orphaned_processing_task_is_failed_and_reported(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """A task stranded in PROCESSING by a restarted scheduler must not hang forever."""
    task, edit_message = await _make_ban_task(monkeypatch, test_services=test_services)
    task.status = TaskStatus.PROCESSING
    task.started_at = datetime.now(UTC) - timedelta(minutes=FEDERATION_TASK_STALE_AFTER_MINUTES + 1)
    await task.save()

    await CleanupOldTasks(test_services).handle()

    text = _edited_text(edit_message)
    assert "❌" in text

    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.FAILED
    assert reloaded.completed_at is not None


@pytest.mark.asyncio
async def test_recently_started_processing_task_is_left_alone(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """A task that is merely slow must never be mistaken for an orphan."""
    task, edit_message = await _make_ban_task(monkeypatch, test_services=test_services)
    task.status = TaskStatus.PROCESSING
    task.started_at = datetime.now(UTC) - timedelta(minutes=1)
    await task.save()

    await CleanupOldTasks(test_services).handle()

    edit_message.assert_not_awaited()
    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.PROCESSING


@pytest.mark.asyncio
async def test_cleanup_expires_completed_but_keeps_failed_forever(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    """FAILED tasks are the record of work still needing a re-do, so they have no TTL."""
    task, _edit_message = await _make_ban_task(monkeypatch, test_services=test_services)
    long_ago = datetime.now(UTC) - timedelta(days=FEDERATION_EXPORT_TTL_DAYS + 1)

    task.status = TaskStatus.COMPLETED
    task.completed_at = long_ago
    await task.save()

    failed_task = FederationTask(
        fed_id="fed-1",
        task_type=FederationTaskType.BAN,
        target_user_id=TARGET_TID,
        user=task.user,
        chat=task.chat,
        status=TaskStatus.FAILED,
        created_at=long_ago,
        completed_at=long_ago,
    )
    await failed_task.insert()

    await CleanupOldTasks(test_services).handle()

    assert await FederationTask.get(task.id) is None, "old COMPLETED tasks should be cleaned up"
    assert await FederationTask.get(failed_task.id) is not None, "old FAILED tasks must be kept indefinitely"


def test_build_task_failed_doc_includes_error() -> None:
    text = build_task_failed_doc("disk on fire").to_html()

    assert "❌" in text
    assert "retry later" in text
    assert "disk on fire" in text


def test_build_task_failed_doc_without_error() -> None:
    assert "retry later" in build_task_failed_doc().to_html()


@pytest.mark.asyncio
async def test_reply_edit_flood_control_does_not_fail_ban_task(db_init: Any, monkeypatch: pytest.MonkeyPatch, test_services: object) -> None:
    from aiogram.exceptions import TelegramRetryAfter

    task, edit_message = await _make_ban_task(monkeypatch, banned_count=2, test_services=test_services)
    edit_message.side_effect = TelegramRetryAfter(
        method=None, message="Too Many Requests: retry after 36", retry_after=36  # type: ignore[arg-type]
    )

    await ProcessFederationBans(test_services).handle()

    reloaded = await FederationTask.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.COMPLETED
    assert reloaded.banned_count == 2
