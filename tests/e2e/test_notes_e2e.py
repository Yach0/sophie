"""End-to-end tests for the Sophie Bot notes module.

Tests cover saving, retrieving, listing, deleting, and searching notes
via bot commands in a group chat context.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from aiogram.enums import ContentType
from aiogram_test_framework import TestClient
from aiogram_test_framework.factories import ChatFactory, MessageFactory, UpdateFactory, UserFactory
from aiogram_test_framework.types import RequestType

from sophie_bot.constants import TELEGRAM_MESSAGE_LENGTH_LIMIT
from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.notes import NoteFile, NoteModel, SaveableParseMode
from src.telegram.modules.notes.handlers.save import SaveNote
from src.telegram.modules.notes.utils.media import MEDIA_CAPTION_LENGTH_LIMIT
from tests.e2e.helpers import create_test_user_and_group, grant_admin


async def _setup_group_and_user(
    test_client: TestClient,
    *,
    chat_id: int,
    user_id: int,
    group_title: str,
    first_name: str,
    username: str,
    admin: bool = False,
) -> tuple[Any, Any, ChatModel]:
    """Create a group and user, send init to register both in DB."""
    group_chat = ChatFactory.create_group(chat_id=chat_id, title=group_title)
    user_wrapper = test_client.create_user(user_id=user_id, first_name=first_name, username=username)

    await test_client.send_message(text="init", from_user=user_wrapper.user, chat=group_chat)

    chat_model = await ChatModel.get_by_tid(chat_id)
    assert chat_model is not None, f"ChatModel for group {chat_id} should exist after init"

    if admin:
        await grant_admin(chat_id, user_id)

    return user_wrapper, group_chat, chat_model


async def _save_note_directly(chat_model: ChatModel, names: tuple[str, ...], text: str) -> NoteModel:
    """Insert a NoteModel directly into the database for test setup."""
    note = NoteModel(
        chat_id=chat_model.tid,
        chat=chat_model,
        names=names,
        text=text,
        version=2,
    )
    await note.insert()
    return note


@pytest.mark.asyncio
@pytest.mark.parametrize("existing_note", [False, True])
async def test_save_hashtag_name_takes_precedence_over_retrieval(test_client: TestClient, existing_note: bool) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    await grant_admin(group.id, user.id)
    chat_model = await ChatModel.get_by_tid(group.id)
    assert chat_model is not None
    if existing_note:
        await _save_note_directly(chat_model, ("example",), "Example note body")

    before = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text="/save #example Example note body", from_user=user, chat=group)

    sends = test_client.capture.get_by_type(RequestType.SEND_MESSAGE)[before:]
    assert len(sends) == 1
    action = "updated" if existing_note else "created"
    assert f"Note was successfully {action}" in (sends[0].text or "")
    saved_note = await NoteModel.get_by_notenames(chat_model.iid, ("example",))
    assert saved_note is not None
    assert saved_note.names == ("example",)
    assert saved_note.text == "Example note body"
    assert saved_note.version == 3

    before = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text="#example", from_user=user, chat=group)
    sends = test_client.capture.get_by_type(RequestType.SEND_MESSAGE)[before:]
    assert len(sends) == 1
    assert "Example note body" in (sends[0].text or "")


@pytest.mark.asyncio
@pytest.mark.parametrize("names", ["#", "#|#example", "#example|#"])
async def test_save_rejects_empty_hashtag_alias(test_client: TestClient, names: str) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    await grant_admin(group.id, user.id)

    before = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text=f"/save {names} Example note body", from_user=user, chat=group)

    sends = test_client.capture.get_by_type(RequestType.SEND_MESSAGE)[before:]
    assert len(sends) == 1
    assert "Please provide at least one valid note name." in (sends[0].text or "")
    assert await NoteModel.find_one(NoteModel.chat_tid == group.id) is None


@pytest.mark.asyncio
async def test_save_hashtag_name_requires_admin(test_client: TestClient) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat_model = await ChatModel.get_by_tid(group.id)
    assert chat_model is not None

    before = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text="/save #example Example note body", from_user=user, chat=group)

    sends = test_client.capture.get_by_type(RequestType.SEND_MESSAGE)[before:]
    assert len(sends) == 1
    assert "admin" in (sends[0].text or "").lower()
    assert await NoteModel.get_by_notenames(chat_model.iid, ("example",)) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("prefix", ["/", "!"])
async def test_clear_with_hashtag_keeps_command_routing(test_client: TestClient, prefix: str) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    await grant_admin(group.id, user.id)
    chat_model = await ChatModel.get_by_tid(group.id)
    assert chat_model is not None
    await _save_note_directly(chat_model, ("example",), "Example note body")

    before = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text=f"{prefix}clear #example", from_user=user, chat=group)

    sends = test_client.capture.get_by_type(RequestType.SEND_MESSAGE)[before:]
    assert len(sends) == 1
    assert "No notes were found with the specified names" in (sends[0].text or "")
    assert await NoteModel.get_by_notenames(chat_model.iid, ("example",)) is not None


@pytest.mark.asyncio
async def test_command_in_later_router_with_hashtag_keeps_routing(test_client: TestClient) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat_model = await ChatModel.get_by_tid(group.id)
    assert chat_model is not None
    await _save_note_directly(chat_model, ("example",), "Example note body")

    before = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text="/rules #example", from_user=user, chat=group)

    sends = test_client.capture.get_by_type(RequestType.SEND_MESSAGE)[before:]
    assert len(sends) == 1
    assert "No rules are set for this chat" in (sends[0].text or "")


@pytest.mark.asyncio
async def test_hashtag_note_ignores_bot_authors_but_answers_humans(test_client: TestClient) -> None:
    human, group, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000099,
        user_id=928000099,
        group_title="Bot Hashtag Notes Group",
        first_name="Human",
        username="human_notes",
    )
    await _save_note_directly(chat_model, ("status",), "Human-triggered note")
    bot_user = UserFactory.create(user_id=928000100, first_name="Relay Bot", is_bot=True)

    before = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text="#status", from_user=bot_user, chat=group)
    after_bot = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text="#status", from_user=human.user, chat=group)
    after_human = test_client.capture.get_by_type(RequestType.SEND_MESSAGE)

    assert after_bot == before
    assert len(after_human) == before + 1
    assert "Human-triggered note" in (after_human[-1].text or "")


@pytest.mark.asyncio
@pytest.mark.parametrize("trigger", ["/get boundary", "#boundary"])
async def test_save_and_retrieve_note_at_text_limit(test_client: TestClient, trigger: str) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    await grant_admin(group.id, user.id)
    text = "a" * TELEGRAM_MESSAGE_LENGTH_LIMIT
    replied_message = MessageFactory.create(text=text, from_user=user, chat=group)
    command_message = MessageFactory.create(
        text="/save boundary", from_user=user, chat=group, reply_to_message=replied_message
    )
    with patch("src.telegram.modules.logging.utils.log.log_event", AsyncMock()):
        await test_client.dispatcher.feed_update(
            bot=test_client.bot, update=UpdateFactory.create_message_update(command_message)
        )
    saved_note = await NoteModel.find_one(NoteModel.chat_tid == group.id)
    assert saved_note is not None
    assert saved_note.text == text

    before = len(test_client.capture.get_by_type(RequestType.SEND_MESSAGE))
    await test_client.send_message(text=trigger, from_user=user, chat=group)
    sends = test_client.capture.get_by_type(RequestType.SEND_MESSAGE)[before:]
    assert len(sends) == 1
    assert sends[0].text == text
    assert sends[0].params["chat_id"] == group.id


@pytest.mark.asyncio
@pytest.mark.parametrize("trigger", ["/get boundary", "#boundary"])
@pytest.mark.parametrize("caption", [False, True])
async def test_retrieve_formatted_note_at_limit(
    test_client: TestClient, trigger: str, caption: bool
) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat_model = await ChatModel.get_by_tid(group.id)
    assert chat_model is not None
    limit = MEDIA_CAPTION_LENGTH_LIMIT if caption else TELEGRAM_MESSAGE_LENGTH_LIMIT
    text = "<b>" + "a" * (limit - 1) + "&amp;</b>"
    note = NoteModel(
        chat_id=group.id,
        chat=chat_model,
        names=("boundary",),
        text=text,
        file=NoteFile(id="boundary-photo", type=ContentType.PHOTO) if caption else None,
        version=2,
    )
    await note.insert()
    request_type = RequestType.SEND_PHOTO if caption else RequestType.SEND_MESSAGE
    before = len(test_client.capture.get_by_type(request_type))
    await test_client.send_message(text=trigger, from_user=user, chat=group)
    sends = test_client.capture.get_by_type(request_type)[before:]
    assert len(sends) == 1
    assert sends[0].params["caption" if caption else "text"] == text
    assert sends[0].params["chat_id"] == group.id
    if caption:
        assert sends[0].params["photo"] == "boundary-photo"


# ---------------------------------------------------------------------------
# test_save_note_success
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_save_note_success(
    test_client: TestClient,
) -> None:
    """Admin saves a note and gets a confirmation message."""

    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000001,
        user_id=928000001,
        group_title="Notes Save Group",
        first_name="AdminSave",
        username="admin_save",
        admin=True,
    )

    with (
        patch("src.telegram.modules.logging.utils.log.log_event", AsyncMock()),
    ):
        requests = await test_client.send_command(
            command="save",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="greeting Hello, welcome to the group!",
        )

    assert requests, "Bot should respond after saving a note"
    response_text = requests[-1].text or ""
    assert "Note was successfully created" in response_text, (
        f"Response should confirm note creation, got: {response_text}"
    )
    assert "greeting" in response_text, f"Response should mention the note name, got: {response_text}"

    saved_note = await NoteModel.find_one(NoteModel.chat_tid == chat_model.tid)
    assert saved_note is not None
    assert saved_note.parse_mode == SaveableParseMode.html
    assert saved_note.version == 3


# ---------------------------------------------------------------------------
# test_save_note_requires_admin
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_save_note_requires_admin(
    test_client: TestClient,
) -> None:
    """Non-admin user cannot save a note — gets denied."""

    user_wrapper, group_chat, _chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000002,
        user_id=928000002,
        group_title="Notes NoAdmin Group",
        first_name="RegularUser",
        username="regular_user_notes",
    )

    # Do NOT patch admin permissions — leave default behavior (non-admin)
    requests = await test_client.send_command(
        command="save",
        from_user=user_wrapper.user,
        chat=group_chat,
        args="secret This should not be saved",
    )

    assert requests, "Bot should respond when non-admin tries to save"
    response_text = requests[-1].text or ""
    assert "administrator" in response_text.lower() or "admin" in response_text.lower(), (
        f"Response should mention admin requirement, got: {response_text}"
    )


@pytest.mark.asyncio
async def test_save_note_rejects_empty_note_names(
    test_client: TestClient,
) -> None:
    """Save rejects a command when all note names are filtered out."""

    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000011,
        user_id=928000011,
        group_title="Notes Empty Names Group",
        first_name="AdminEmptyNames",
        username="admin_empty_names",
    )

    fake_reply = AsyncMock()
    fake_event = type(
        "FakeEvent",
        (),
        {
            "from_user": user_wrapper.user,
            "chat": group_chat,
            "reply": fake_reply,
            "message_id": 1,
        },
    )()
    handler = SaveNote.__new__(SaveNote)
    handler.event = fake_event
    handler.data = {
        "context": SimpleNamespace(connection=object()),
        "notenames": (),
        "description": "",
        "text_with_buttons": {},
    }

    save_mock = AsyncMock()
    handler.save = save_mock

    await handler.handle()

    fake_reply.assert_awaited_once()
    assert fake_reply.await_args is not None
    response_text = fake_reply.await_args.args[0]
    assert "valid note name" in response_text.lower(), f"Response should reject empty names, got: {response_text}"
    save_mock.assert_not_awaited()

    saved_note = await NoteModel.find_one(NoteModel.chat_tid == chat_model.tid)
    assert saved_note is None, "No note should be created when all note names are filtered out"


# ---------------------------------------------------------------------------
# test_get_note_success
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_note_success(
    test_client: TestClient,
) -> None:
    """Retrieve an existing note by name."""

    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000003,
        user_id=928000003,
        group_title="Notes Get Group",
        first_name="NoteGetter",
        username="note_getter",
    )

    note = await _save_note_directly(chat_model, ("rules",), "Please follow the group rules!")

    get_note_mock = AsyncMock(return_value=note)
    with patch.object(NoteModel, "get_by_notenames", get_note_mock):
        requests = await test_client.send_command(
            command="get",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="rules",
        )

    assert requests, "Bot should respond when getting a note"
    response_text = requests[-1].text or ""
    assert "Please follow the group rules!" in response_text, f"Response should contain note text, got: {response_text}"


# ---------------------------------------------------------------------------
# test_get_note_not_found
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_note_not_found(
    test_client: TestClient,
) -> None:
    """Getting a non-existent note returns an error message."""

    user_wrapper, group_chat, _chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000004,
        user_id=928000004,
        group_title="Notes NotFound Group",
        first_name="NoteFinder",
        username="note_finder",
    )

    get_note_mock = AsyncMock(return_value=None)
    with patch.object(NoteModel, "get_by_notenames", get_note_mock):
        requests = await test_client.send_command(
            command="get",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="nonexistent",
        )

    assert requests, "Bot should respond when note is not found"
    response_text = requests[-1].text or ""
    assert "No note was found" in response_text or "nonexistent" in response_text, (
        f"Response should indicate note was not found, got: {response_text}"
    )


# ---------------------------------------------------------------------------
# test_notes_list_success
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_notes_list_success(
    test_client: TestClient,
) -> None:
    """Listing notes in a chat that has notes."""

    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000005,
        user_id=928000005,
        group_title="Notes List Group",
        first_name="NoteLister",
        username="note_lister",
    )

    note_one = await _save_note_directly(chat_model, ("welcome",), "Welcome to the group!")
    note_two = await _save_note_directly(chat_model, ("faq",), "Frequently asked questions")

    get_chat_notes_mock = AsyncMock(return_value=[note_one, note_two])
    with patch.object(NoteModel, "get_chat_notes", get_chat_notes_mock):
        requests = await test_client.send_command(
            command="notes",
            from_user=user_wrapper.user,
            chat=group_chat,
        )

    assert requests, "Bot should respond to /notes command"
    response_text = requests[-1].text or ""
    assert "welcome" in response_text, f"Response should list 'welcome' note, got: {response_text}"
    assert "faq" in response_text, f"Response should list 'faq' note, got: {response_text}"


@pytest.mark.asyncio
async def test_notes_initial_page_has_navigation_and_preserves_search(test_client: TestClient) -> None:
    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000050,
        user_id=928000050,
        group_title="Notes Navigation Group",
        first_name="NavigationLister",
        username="navigation_lister",
    )
    notes = [
        await _save_note_directly(chat_model, (f"note{note_index}",), f"Note {note_index}")
        for note_index in range(1, 10)
    ]

    bot_user = UserFactory.create(user_id=42, first_name="Sophie", username="sophie_bot", is_bot=True)
    with patch(
        "src.telegram.modules.notes.handlers.list.semantic_search_notes",
        AsyncMock(return_value=notes),
    ):
        requests = await test_client.send_command(
            command="notes",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="note",
        )
        assert requests[-1].reply_markup is not None
        inline_buttons = [
            button
            for row in requests[-1].reply_markup.get("inline_keyboard", [])
            for button in row
        ]
        next_button = next(
            (button for button in inline_buttons if "▶️" in button.get("text", "") or button.get("text") == "Next"),
            None,
        )
        assert next_button is not None
        next_callback_data = next_button.get("callback_data")
        assert next_callback_data is not None

        wizard_message = MessageFactory.create(text="Notes", from_user=bot_user, chat=group_chat)
        next_requests = await test_client.send_callback(
            next_callback_data,
            from_user=user_wrapper.user,
            message=wizard_message,
        )
    assert any("note9" in str(request.params) for request in next_requests)


@pytest.mark.asyncio
async def test_notes_pagination_keeps_each_list_search_context(test_client: TestClient) -> None:
    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000051,
        user_id=928000051,
        group_title="Notes Concurrent Lists Group",
        first_name="ConcurrentLister",
        username="concurrent_lister",
    )
    alpha_notes = [
        await _save_note_directly(chat_model, (f"alpha{note_index}",), f"Alpha {note_index}")
        for note_index in range(1, 10)
    ]
    beta_notes = [
        await _save_note_directly(chat_model, (f"beta{note_index}",), f"Beta {note_index}")
        for note_index in range(1, 10)
    ]
    with patch(
        "src.telegram.modules.notes.handlers.list.semantic_search_notes",
        AsyncMock(side_effect=lambda chat_iid, search, **kwargs: alpha_notes if search == "alpha" else beta_notes),
    ):
        first_requests = await test_client.send_command(
            command="notes",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="alpha",
        )
        first_buttons = [
            button
            for row in (first_requests[-1].reply_markup or {}).get("inline_keyboard", [])
            for button in row
        ]
        first_next_callback = next(
            (
                button["callback_data"]
                for button in first_buttons
                if "▶️" in button.get("text", "") or button.get("text") == "Next"
            ),
            None,
        )
        assert first_next_callback is not None

        await test_client.send_command(
            command="notes",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="beta",
        )
        bot_user = UserFactory.create(user_id=42, first_name="Sophie", username="sophie_bot", is_bot=True)
        first_list_message = MessageFactory.create(text="Alpha notes", from_user=bot_user, chat=group_chat)
        page_requests = await test_client.send_callback(
            first_next_callback,
            from_user=user_wrapper.user,
            message=first_list_message,
        )
    rendered_text = "\n".join(request.text or "" for request in page_requests)

    assert "alpha9" in rendered_text
    assert "beta9" not in rendered_text

# test_notes_list_empty
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_notes_list_empty(
    test_client: TestClient,
) -> None:
    """Listing notes when no notes exist shows appropriate message."""

    user_wrapper, group_chat, _chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000006,
        user_id=928000006,
        group_title="Notes Empty Group",
        first_name="EmptyLister",
        username="empty_lister",
    )

    get_chat_notes_mock = AsyncMock(return_value=[])
    with patch.object(NoteModel, "get_chat_notes", get_chat_notes_mock):
        requests = await test_client.send_command(
            command="notes",
            from_user=user_wrapper.user,
            chat=group_chat,
        )

    assert requests, "Bot should respond to /notes even when no notes exist"
    response_text = requests[-1].text or ""
    assert "No notes found" in response_text, f"Response should indicate no notes, got: {response_text}"


# ---------------------------------------------------------------------------
# test_notes_list_with_search
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_notes_list_with_search(
    test_client: TestClient,
) -> None:
    """Search uses the selected semantic results rather than filtering note names."""

    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000007,
        user_id=928000007,
        group_title="Notes Search Filter Group",
        first_name="SearchLister",
        username="search_lister",
    )

    note_welcome = await _save_note_directly(chat_model, ("welcome",), "Welcome to the group!")
    await _save_note_directly(chat_model, ("rules",), "Group rules here")
    note_welcome_back = await _save_note_directly(chat_model, ("welcome-back",), "Welcome back!")

    with patch(
        "src.telegram.modules.notes.handlers.list.semantic_search_notes",
        AsyncMock(return_value=[note_welcome, note_welcome_back]),
    ):
        requests = await test_client.send_command(
            command="notes",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="how do I greet new members?",
        )

    assert requests, "Bot should respond to /notes with search"
    response_text = requests[-1].text or ""
    assert "welcome" in response_text, f"Response should include matching notes, got: {response_text}"
    assert "rules" not in response_text


# ---------------------------------------------------------------------------
# test_delnote_success
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delnote_success(
    test_client: TestClient,
) -> None:
    """Admin successfully deletes a note."""

    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000008,
        user_id=928000008,
        group_title="Notes Delete Group",
        first_name="AdminDeleter",
        username="admin_deleter",
        admin=True,
    )

    note = await _save_note_directly(chat_model, ("obsolete",), "This note is outdated")

    get_note_mock = AsyncMock(return_value=note)

    with (
        patch("src.telegram.modules.logging.utils.log.log_event", AsyncMock()),
        patch.object(NoteModel, "get_by_notenames", get_note_mock),
    ):
        requests = await test_client.send_command(
            command="delnote",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="obsolete",
        )

    assert requests, "Bot should respond after deleting a note"
    response_text = requests[-1].text or ""
    assert "Note was successfully deleted" in response_text, f"Response should confirm deletion, got: {response_text}"
    assert "obsolete" in response_text, f"Response should mention deleted note name, got: {response_text}"


# ---------------------------------------------------------------------------
# test_delnote_requires_admin
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delnote_requires_admin(
    test_client: TestClient,
) -> None:
    """Non-admin cannot delete a note."""

    user_wrapper, group_chat, _chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000009,
        user_id=928000009,
        group_title="Notes DelNoAdmin Group",
        first_name="RegularDeleter",
        username="regular_deleter",
    )

    # Do NOT patch admin permissions
    requests = await test_client.send_command(
        command="delnote",
        from_user=user_wrapper.user,
        chat=group_chat,
        args="something",
    )

    assert requests, "Bot should respond when non-admin tries to delete"
    response_text = requests[-1].text or ""
    assert "administrator" in response_text.lower() or "admin" in response_text.lower(), (
        f"Response should mention admin requirement, got: {response_text}"
    )


# ---------------------------------------------------------------------------
# test_delnote_not_found
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delnote_not_found(
    test_client: TestClient,
) -> None:
    """Deleting a non-existent note returns an error."""

    user_wrapper, group_chat, _chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000010,
        user_id=928000010,
        group_title="Notes DelNotFound Group",
        first_name="DelFinder",
        username="del_finder",
        admin=True,
    )

    get_note_mock = AsyncMock(return_value=None)
    with (
        patch.object(NoteModel, "get_by_notenames", get_note_mock),
    ):
        requests = await test_client.send_command(
            command="delnote",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="ghost",
        )

    assert requests, "Bot should respond when deleting a non-existent note"
    response_text = requests[-1].text or ""
    assert "No notes were found" in response_text or "ghost" in response_text, (
        f"Response should indicate note not found, got: {response_text}"
    )


# ---------------------------------------------------------------------------
# test_save_note_stores_names_lowercased
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_save_note_stores_names_lowercased(
    test_client: TestClient,
) -> None:
    """`/save Rules` must store "rules".

    Lowercase-on-write is the invariant the case-insensitive retrieval in `get_by_notenames` relies
    on (see tests/test_notes_name_normalization.py), so it is pinned at the handler level too.
    """

    user_wrapper, group_chat, chat_model = await _setup_group_and_user(
        test_client,
        chat_id=-1002800000020,
        user_id=928000020,
        group_title="Notes Case Group",
        first_name="AdminCase",
        username="admin_case",
        admin=True,
    )

    with (
        patch("src.telegram.modules.logging.utils.log.log_event", AsyncMock()),
    ):
        requests = await test_client.send_command(
            command="save",
            from_user=user_wrapper.user,
            chat=group_chat,
            args="Rules Please follow the group rules!",
        )

    saved_note = await NoteModel.find_one(NoteModel.chat_tid == chat_model.tid)
    assert saved_note is not None
    assert saved_note.names == ("rules",), f"/save Rules should store 'rules', got: {saved_note.names}"

    # The confirmation must advertise the name that actually works, not the casing the user typed.
    response_text = requests[-1].text or ""
    assert "#rules" in response_text, f"Confirmation should point at #rules, got: {response_text}"
