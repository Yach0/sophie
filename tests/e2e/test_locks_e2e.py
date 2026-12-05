"""End-to-end tests for locks: /lock persists and the enforcer deletes matching messages.

Locks enforcement is an outer middleware registered by the module, so it runs in the real
dispatcher. A locked message from a non-admin is deleted (captured deleteMessage); admins and
unlocked types pass through.
"""

from __future__ import annotations

import pytest
from aiogram.types import InlineKeyboardMarkup, Message, RichMessage, Update
from aiogram_test_framework import TestClient
from aiogram_test_framework.factories import MessageFactory, UserFactory
from aiogram_test_framework.types import RequestType

from sophie_bot.config import CONFIG
from sophie_bot.db.models import ChatModel, LocksModel
from sophie_bot.db.models.group_user_whitelist import GroupUserWhitelistModel
from src.telegram.modules.locks.callbacks import UnlockAllCallback
from src.telegram.utils.group_whitelist import add_user_to_group_whitelist
from tests.e2e.helpers import (
    create_test_user_and_group,
    grant_admin,
    grant_bot_admin,
    next_group_id,
    next_user_id,
    set_feature,
)


async def _group_with_member(test_client: TestClient) -> tuple[object, object, object]:
    admin, group, _model = await create_test_user_and_group(test_client, group_title="Locks Group")
    await grant_admin(group.id, admin.id)
    await grant_bot_admin(group.id)

    member = test_client.create_user(user_id=next_user_id(), first_name="Member", username="locks_member")
    await test_client.send_message(text="init", from_user=member.user, chat=group)
    return admin, group, member.user


async def _locked_types(group_tid: int) -> set[str]:
    chat = await ChatModel.get_by_tid(group_tid)
    assert chat is not None
    return (await LocksModel.get_by_chat_iid(chat.iid)).locked_types


def _deleted(requests: list) -> list:
    return [request for request in requests if request.request_type == RequestType.DELETE_MESSAGE]


@pytest.mark.asyncio
async def test_lock_command_persists(test_client: TestClient) -> None:
    admin, group, _member = await _group_with_member(test_client)

    requests = await test_client.send_command(command="lock", from_user=admin, args="text", chat=group)

    assert any("lock added" in (request.text or "").lower() for request in requests)
    assert "text" in await _locked_types(group.id)


@pytest.mark.asyncio
async def test_lock_command_requires_admin(test_client: TestClient) -> None:
    _admin, group, member = await _group_with_member(test_client)

    requests = await test_client.send_command(command="lock", from_user=member, args="text", chat=group)

    assert any("administrator" in (request.text or "").lower() for request in requests)
    assert "text" not in await _locked_types(group.id)


@pytest.mark.asyncio
async def test_locked_message_from_member_is_deleted(test_client: TestClient) -> None:
    admin, group, member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args="text", chat=group)

    requests = await test_client.send_message(text="just some chatter", from_user=member, chat=group)

    assert _deleted(requests), "A locked text message from a member should be deleted"


@pytest.mark.asyncio
async def test_locked_message_from_admin_is_kept(test_client: TestClient) -> None:
    admin, group, _member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args="text", chat=group)

    requests = await test_client.send_message(text="admins may speak freely", from_user=admin, chat=group)

    assert not _deleted(requests), "Admins are exempt from lock enforcement"


@pytest.mark.asyncio
async def test_locked_message_from_group_whitelisted_user_is_kept(test_client: TestClient) -> None:
    await set_feature(test_client, "group_user_whitelist", True)
    admin, group, member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args="text", chat=group)
    await add_user_to_group_whitelist(
        group.id,
        member.id,
        redis=test_client.dispatcher.workflow_data["services"].redis,
    )

    requests = await test_client.send_message(text="whitelisted users may speak", from_user=member, chat=group)

    assert not _deleted(requests)


@pytest.mark.asyncio
async def test_locked_message_is_deleted_when_user_is_whitelisted_only_elsewhere(test_client: TestClient) -> None:
    await set_feature(test_client, "group_user_whitelist", True)
    admin, group, member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args="text", chat=group)
    await GroupUserWhitelistModel.add_user(next_group_id(), member.id)

    requests = await test_client.send_message(text="not whitelisted here", from_user=member, chat=group)

    assert _deleted(requests)


@pytest.mark.asyncio
async def test_unlock_stops_enforcement(test_client: TestClient) -> None:
    admin, group, member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args="text", chat=group)

    await test_client.send_command(command="unlock", from_user=admin, args="text", chat=group)
    assert "text" not in await _locked_types(group.id)

    requests = await test_client.send_message(text="now allowed", from_user=member, chat=group)
    assert not _deleted(requests), "An unlocked type must no longer be deleted"


@pytest.mark.asyncio
async def test_locks_list_shows_locked_types(test_client: TestClient) -> None:
    admin, group, _member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args="text", chat=group)

    requests = await test_client.send_command(command="locks", from_user=admin, chat=group)

    assert any("text" in (request.text or "") for request in requests)


@pytest.mark.asyncio
async def test_unlockall_clears_every_lock_after_confirm(test_client: TestClient) -> None:
    admin, group, _member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args="text", chat=group)
    await test_client.send_command(command="lock", from_user=admin, args="url", chat=group)
    assert {"text", "url"} <= await _locked_types(group.id)

    prompt_requests = await test_client.send_command(command="unlockall", from_user=admin, chat=group)
    markup_data_candidates = (
        request.params.get("reply_markup")
        for request in reversed(prompt_requests)
        if request.params.get("reply_markup")
    )
    markup_data = next(markup_data_candidates, None)
    assert markup_data is not None
    markup = InlineKeyboardMarkup.model_validate(markup_data)
    confirm_data = UnlockAllCallback(user_id=admin.id).pack()
    assert any(button.callback_data == confirm_data for row in markup.inline_keyboard for button in row), (
        "unlockall should offer a confirmation button"
    )

    bot_user = UserFactory.create(user_id=CONFIG.bot_id, first_name="Sophie", is_bot=True)
    prompt = MessageFactory.create(text="Unlock all?", from_user=bot_user, chat=group, reply_markup=markup)
    await test_client.send_callback(confirm_data, from_user=admin, message=prompt)

    assert not await _locked_types(group.id), "Confirming unlockall should remove every lock"


RUSSIAN_TEXT = "Это сообщение написано на русском языке, и его необходимо удалить из группы."


@pytest.mark.asyncio
@pytest.mark.parametrize("lock_type", ["cyrillic", "language:ru", "text"])
@pytest.mark.parametrize("block_type", ["paragraph", "table"])
@pytest.mark.parametrize("edited", [False, True])
async def test_locked_nested_rich_message_is_deleted(
    test_client: TestClient, lock_type: str, block_type: str, edited: bool
) -> None:
    admin, group, member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args=lock_type, chat=group)
    assert lock_type in await _locked_types(group.id)
    nested_text = [{"type": "bold", "text": [{"type": "italic", "text": RUSSIAN_TEXT}]}]
    block = {"type": "paragraph", "text": nested_text}
    if block_type == "table":
        block = {
            "type": "table",
            "cells": [
                [
                    {"text": "Heading", "align": "left", "valign": "top"},
                    {"text": nested_text, "align": "left", "valign": "top"},
                ]
            ],
        }
    message = MessageFactory.create(text=None, from_user=member, chat=group).model_copy(
        update={"rich_message": RichMessage.model_validate({"blocks": [block]})}
    )
    assert message.text is None
    test_client.capture.clear()

    await test_client.dispatcher.feed_update(
        bot=test_client.bot,
        update=Update(
            update_id=message.message_id,
            message=message if not edited else None,
            edited_message=message if edited else None,
        ),
    )

    deleted = test_client.capture.get_by_type(RequestType.DELETE_MESSAGE)
    assert len(deleted) == 1
    assert deleted[0].params["chat_id"] == group.id
    assert deleted[0].params["message_id"] == message.message_id


@pytest.mark.asyncio
@pytest.mark.parametrize("source", ["text", "caption", "rich", "table"])
@pytest.mark.parametrize(
    ("lock_type", "content"),
    [
        ("cyrillic", RUSSIAN_TEXT),
        ("language:ru", RUSSIAN_TEXT),
        ("cjk", "中文文本"),
        ("arabic", "مرحبا بالعالم"),
        ("rtl", "שלום עולם"),
        ("emoji", "hello 🙂"),
        ("emojionly", "🙂 🙂"),
        ("zalgo", "a" + "\u0301" * 8),
    ],
)
async def test_text_pattern_locks_preserve_plain_and_caption_enforcement(
    test_client: TestClient, source: str, lock_type: str, content: str
) -> None:
    admin, group, member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args=lock_type, chat=group)
    message = MessageFactory.create(text=content if source == "text" else None, from_user=member, chat=group)
    if source == "caption":
        message = Message.model_validate(
            message.model_dump()
            | {
                "caption": content,
                "photo": [{"file_id": "photo", "file_unique_id": "photo", "width": 1, "height": 1}],
            }
        )
    elif source == "rich":
        message = message.model_copy(
            update={
                "rich_message": RichMessage.model_validate(
                    {"blocks": [{"type": "paragraph", "text": [{"type": "bold", "text": content}]}]}
                )
            }
        )
    elif source == "table":
        message = message.model_copy(
            update={
                "rich_message": RichMessage.model_validate(
                    {
                        "blocks": [
                            {
                                "type": "table",
                                "cells": [
                                    [
                                        {"text": content, "align": "left", "valign": "top"},
                                        {"text": content, "align": "left", "valign": "top"},
                                    ]
                                ],
                            }
                        ]
                    }
                )
            }
        )
    test_client.capture.clear()

    await test_client.dispatcher.feed_update(
        bot=test_client.bot, update=Update(update_id=message.message_id, message=message)
    )

    deleted = test_client.capture.get_by_type(RequestType.DELETE_MESSAGE)
    assert len(deleted) == 1
    assert deleted[0].params["message_id"] == message.message_id


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("lock_type", "payload", "should_delete"),
    [
        ("cyrillic", {"rich_message": {"blocks": [{"type": "paragraph", "text": "Hello"}]}}, False),
        ("language:ru", {"rich_message": {"blocks": [{"type": "paragraph", "text": "Привет"}]}}, False),
        ("text", {"caption": RUSSIAN_TEXT}, False),
        (
            "text",
            {"text": "Hello", "photo": [{"file_id": "photo", "file_unique_id": "photo", "width": 1, "height": 1}]},
            False,
        ),
        ("text", {"rich_message": {"blocks": [{"type": "divider"}]}}, False),
        (
            "text",
            {
                "rich_message": {
                    "blocks": [
                        {"type": "paragraph", "text": "Photo follows"},
                        {
                            "type": "photo",
                            "photo": [{"file_id": "photo", "file_unique_id": "photo", "width": 1, "height": 1}],
                        },
                    ]
                }
            },
            False,
        ),
        (
            "text",
            {
                "rich_message": {
                    "blocks": [
                        {"type": "paragraph", "text": "Photo follows"},
                        {
                            "type": "details",
                            "summary": "Media",
                            "blocks": [
                                {
                                    "type": "photo",
                                    "photo": [{"file_id": "photo", "file_unique_id": "photo", "width": 1, "height": 1}],
                                },
                            ],
                        },
                    ]
                }
            },
            False,
        ),
        ("text", {"text": "Hello"}, True),
        (
            "invitelink",
            {
                "text": "t.me/+invite",
                "entities": [{"type": "url", "offset": 0, "length": 12}],
                "rich_message": {"blocks": [{"type": "paragraph", "text": "Different fallback"}]},
            },
            True,
        ),
        (
            "botlink",
            {"caption": "t.me/examplebot", "caption_entities": [{"type": "url", "offset": 0, "length": 15}]},
            True,
        ),
        ("url", {"text": "https://example.test"}, False),
        ("url", {"text": "https://example.test", "entities": [{"type": "url", "offset": 0, "length": 20}]}, True),
        ("spoiler", {"caption": "secret", "caption_entities": [{"type": "spoiler", "offset": 0, "length": 6}]}, True),
        ("photo", {"photo": [{"file_id": "photo", "file_unique_id": "photo", "width": 1, "height": 1}]}, True),
    ],
)
async def test_locks_preserve_text_entity_and_media_semantics(
    test_client: TestClient, lock_type: str, payload: dict[str, object], should_delete: bool
) -> None:
    admin, group, member = await _group_with_member(test_client)
    await test_client.send_command(command="lock", from_user=admin, args=lock_type, chat=group)
    base = MessageFactory.create(text=None, from_user=member, chat=group)
    message = Message.model_validate(base.model_dump() | payload)
    test_client.capture.clear()

    await test_client.dispatcher.feed_update(
        bot=test_client.bot, update=Update(update_id=message.message_id, message=message)
    )

    deleted = test_client.capture.get_by_type(RequestType.DELETE_MESSAGE)
    assert bool(deleted) is should_delete
    if should_delete:
        assert len(deleted) == 1
        assert deleted[0].params["message_id"] == message.message_id
