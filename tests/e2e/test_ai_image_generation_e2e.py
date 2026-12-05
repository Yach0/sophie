from __future__ import annotations

import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import ExitStack
from io import BytesIO
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import EditMessageText, SendPhoto, SendRichMessage, TelegramMethod
from aiogram.types import (
    BufferedInputFile,
    InputMediaPhoto,
    InputRichMessage,
    MessageEntity,
    PhotoSize,
    Update,
    UserProfilePhotos,
)
from aiogram_test_framework import TestClient
from aiogram_test_framework.factories import ChatFactory, MessageFactory, UserFactory
from pydantic_ai.messages import (
    BinaryContent,
    ModelMessage,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from sophie_bot.db.models import ChatModel
from sophie_bot.db.models.ai.ai_mode import AIMode, AIModeModel
from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from src.shared.config import CONFIG
from src.telegram.modules.ai.utils.cache_messages import get_cached_messages
from src.telegram.modules.ai.utils.media.image_generation import ReferenceImage
from src.telegram.modules.ai.utils.models.ai_model_plan import AIModelCandidate, build_model_plan
from src.telegram.modules.ai.utils.modern_context import user_prompt_text
from tests.e2e.helpers import create_test_user_and_group, set_feature
from tests.e2e.test_ai_filter_reply_pipeline import _telegram_rich_response
from tests.utils.ai_tokenizers import bundled_test_tokenizers  # noqa: F401


@pytest.mark.parametrize("trigger", ["command", "pm"])
@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize(
    "outcome", ["success", "reject_inline", "free", "flag_disabled", "provider_failure", "revoked"]
)
async def test_image_tool_through_chatbot(test_client: TestClient, streaming: bool, outcome: str, trigger: str) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    if trigger == "pm":
        group = ChatFactory.create_private(chat_id=user.id, first_name=user.first_name)
        await test_client.send_command(command="ai", from_user=user, chat=group)
    expected_mode = AIMode.sophie_pm if trigger == "pm" else AIMode.support
    chat = await ChatModel.get_by_tid(group.id)
    assert chat is not None
    await AIModeModel.set_mode(chat, AIMode.support)
    await set_feature(test_client, "ai_moderation", False, chat_tid=group.id)
    await set_feature(test_client, "ai_chatbot_image_generation", outcome != "flag_disabled", chat_tid=group.id)
    usage = AIUsageModel(chat=chat, pro=outcome != "free")
    await usage.insert()
    photo_bytes = b"GENERATED_IMAGE_BYTES_NEVER_IN_HISTORY"
    provider = AsyncMock(return_value=photo_bytes)
    if outcome == "provider_failure":
        provider.side_effect = httpx.ReadTimeout("provider timed out")
    model_messages: list[ModelMessage] = []

    async def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        model_messages.extend(messages)
        tool_names = {tool.name for tool in info.function_tools}
        instructions = info.instructions or ""
        if outcome in {"free", "flag_disabled"}:
            assert "generate_image" not in tool_names
            assert "generate_image" not in instructions
            return ModelResponse(parts=[TextPart("Image generation is unavailable for this chat.")])
        assert "generate_image" in tool_names
        assert "generate_image" in instructions
        for part in messages[-1].parts:
            if isinstance(part, ToolReturnPart) and part.tool_name == "generate_image":
                return ModelResponse(parts=[TextPart(str(part.content))])
        if outcome == "revoked":
            await usage.set({"pro": False})
        return ModelResponse(
            parts=[ToolCallPart("generate_image", {"prompt": "a watercolor fox"}, tool_call_id="image")]
        )

    async def stream(messages: list[ModelMessage], info: AgentInfo) -> AsyncIterator[str | dict[int, DeltaToolCall]]:
        for position, part in enumerate((await respond(messages, info)).parts):
            if isinstance(part, TextPart):
                yield part.content
            elif isinstance(part, ToolCallPart):
                yield {
                    position: DeltaToolCall(
                        name=part.tool_name, json_args=part.args_as_json_str(), tool_call_id=part.tool_call_id
                    )
                }

    photos: list[SendPhoto] = []
    inline_replies: list[InputRichMessage] = []

    async def capture[Result](
        make_request: Callable[[Bot, TelegramMethod[Result]], Awaitable[Result]],
        bot: Bot,
        method: TelegramMethod[Result],
    ) -> Result:
        if isinstance(method, SendPhoto):
            photos.append(method)
        elif (
            isinstance(method, (SendRichMessage, EditMessageText)) and method.rich_message and method.rich_message.media
        ):
            inline_replies.append(method.rich_message)
            if outcome == "reject_inline":
                raise TelegramBadRequest(method, "RICH_MESSAGE_PHOTO_URL_INVALID")
        return await make_request(bot, method)

    model = FunctionModel(respond, stream_function=stream, model_name="gpt-4o")
    plan = build_model_plan([AIModelCandidate(model=model, model_name=model.model_name, context_window_tokens=32000)])
    with ExitStack() as stack:
        _telegram_rich_response(test_client, stack, bind_bot=True)
        stack.enter_context(patch("src.telegram.modules.ai.agent_tools.image_generation.generate_image", provider))
        stack.enter_context(patch("src.telegram.modules.ai.utils.ai_run.get_ai_model", return_value=model))
        stack.enter_context(
            patch(
                "src.telegram.modules.ai.utils.ai_chatbot_reply.get_chat_default_model_plan", AsyncMock(return_value=plan)
            )
        )
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.ai_quota.estimate_model_credit_cost", AsyncMock(return_value=0))
        )
        stack.enter_context(patch.object(test_client.bot, "send_chat_action", AsyncMock(return_value=True)))
        if not streaming:
            stack.enter_context(
                patch(
                    "src.telegram.modules.ai.utils.ai_chatbot_reply.build_message_streamer", AsyncMock(return_value=None)
                )
            )
        middleware = test_client.bot.session.middleware
        middleware.register(capture)
        stack.callback(middleware.unregister, capture)
        if trigger == "pm":
            requests = await test_client.send_message(text="Draw a watercolor fox", from_user=user, chat=group)
        else:
            requests = await test_client.send_command(
                command="ai", args="Draw a watercolor fox", from_user=user, chat=group
            )

    rich_replies = [request for request in requests if "rich_message" in request.params]
    final = rich_replies[-1]
    final_html = final.params["rich_message"]["html"]
    if outcome in {"success", "reject_inline"}:
        assert "attached inline" in final_html
        assert len(inline_replies) == 1
        inline = inline_replies[0]
        assert inline.html is not None and inline.media is not None
        assert len(inline.media) == 1
        item = inline.media[0]
        assert item.id == "generated-image"
        assert 'tg://photo?id=generated-image"' in inline.html
        assert isinstance(item.media, InputMediaPhoto) and isinstance(item.media.media, BufferedInputFile)
        assert item.media.media.data == photo_bytes
    elif outcome in {"free", "flag_disabled"}:
        assert "unavailable" in final_html
        assert not inline_replies
    elif outcome == "revoked":
        assert "requires Pro" in final_html
        assert not inline_replies
    else:
        assert "failed" in final_html
        assert not inline_replies

    if outcome == "success":
        assert "<img" in final_html
        assert not photos
    elif outcome == "reject_inline":
        assert "<img" not in final_html
        assert len(photos) == 1
        assert photos[0].chat_id == group.id
        assert final.response is not None
        assert photos[0].reply_parameters is not None
        assert photos[0].reply_parameters.message_id == final.response.message_id
        assert isinstance(photos[0].photo, BufferedInputFile)
        assert photos[0].photo.data == photo_bytes
    else:
        assert not photos

    if outcome in {"free", "flag_disabled", "revoked"}:
        provider.assert_not_called()
    else:
        provider.assert_awaited_once_with(
            "a watercolor fox",
            expected_mode,
            redis=test_client.dispatcher.workflow_data["services"].redis,
            references=(),
        )
    assert photo_bytes.decode() not in repr(model_messages)
    cached = await get_cached_messages(group.id, redis=test_client.dispatcher.workflow_data["services"].redis)
    assert photo_bytes.decode() not in repr(cached)
    assert all("<img" not in (entry.text or "") for entry in cached)


async def test_generated_image_and_mermaid_share_inline_slideshow(test_client: TestClient) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat = await ChatModel.get_by_tid(group.id)
    assert chat is not None
    await AIModeModel.set_mode(chat, AIMode.support)
    await set_feature(test_client, "ai_moderation", False, chat_tid=group.id)
    await set_feature(test_client, "ai_chatbot_image_generation", True, chat_tid=group.id)
    await set_feature(test_client, "ai_chatbot_mermaid_attachments", True, chat_tid=group.id)
    await AIUsageModel(chat=chat, pro=True).insert()

    photo_bytes = b"\x89PNG\r\n\x1a\ngenerated-photo"
    mermaid_bytes = b"\x89PNG\r\n\x1a\nmermaid-diagram"
    provider = AsyncMock(return_value=photo_bytes)

    async def respond(messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        for part in messages[-1].parts:
            if isinstance(part, ToolReturnPart) and part.tool_name == "generate_image":
                return ModelResponse(
                    parts=[TextPart("Here is both.\n\n```mermaid\nflowchart LR\n    A --> B\n```\n\nDone.")]
                )
        return ModelResponse(
            parts=[ToolCallPart("generate_image", {"prompt": "a watercolor fox"}, tool_call_id="image")]
        )

    inline_replies: list[InputRichMessage] = []

    async def capture[Result](
        make_request: Callable[[Bot, TelegramMethod[Result]], Awaitable[Result]],
        bot: Bot,
        method: TelegramMethod[Result],
    ) -> Result:
        if isinstance(method, (SendRichMessage, EditMessageText)) and method.rich_message and method.rich_message.media:
            inline_replies.append(method.rich_message)
        return await make_request(bot, method)

    model = FunctionModel(respond, model_name="gpt-4o")
    plan = build_model_plan([AIModelCandidate(model=model, model_name=model.model_name, context_window_tokens=32000)])
    with ExitStack() as stack:
        _telegram_rich_response(test_client, stack, bind_bot=True)
        stack.enter_context(patch("src.telegram.modules.ai.agent_tools.image_generation.generate_image", provider))
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.delivery.mermaid_attachments._render_png", AsyncMock(return_value=mermaid_bytes))
        )
        stack.enter_context(patch("src.telegram.modules.ai.utils.ai_run.get_ai_model", return_value=model))
        stack.enter_context(
            patch(
                "src.telegram.modules.ai.utils.ai_chatbot_reply.get_chat_default_model_plan", AsyncMock(return_value=plan)
            )
        )
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.ai_quota.estimate_model_credit_cost", AsyncMock(return_value=0))
        )
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.ai_chatbot_reply.build_message_streamer", AsyncMock(return_value=None))
        )
        middleware = test_client.bot.session.middleware
        middleware.register(capture)
        stack.callback(middleware.unregister, capture)
        await test_client.send_command(command="ai", args="Draw a fox and a flowchart", from_user=user, chat=group)

    assert len(inline_replies) == 1
    inline = inline_replies[0]
    assert inline.html is not None and inline.media is not None
    assert "<tg-slideshow>" in inline.html
    assert [item.id for item in inline.media] == ["mermaid-1", "generated-image"]
    assert 'tg://photo?id=mermaid-1"' in inline.html
    assert 'tg://photo?id=generated-image"' in inline.html


@pytest.mark.parametrize("reply_to_author", [False, True])
async def test_profile_picture_inspected_and_passed_to_image_generation(
    test_client: TestClient, reply_to_author: bool
) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    target_user = UserFactory.create(first_name="Sam") if reply_to_author else user
    chat = await ChatModel.get_by_tid(group.id)
    assert chat is not None
    await AIModeModel.set_mode(chat, AIMode.support)
    await set_feature(test_client, "ai_moderation", False, chat_tid=group.id)
    await set_feature(test_client, "ai_chatbot_image_generation", True, chat_tid=group.id)
    await AIUsageModel(chat=chat, pro=True).insert()

    avatar_bytes = b"\xff\xd8\xff\xe0profile-avatar"
    generated_bytes = b"\x89PNG\r\n\x1a\ncyberpunk-samurai"
    provider = AsyncMock(return_value=generated_bytes)
    saw_avatar_in_model_input = False

    async def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        nonlocal saw_avatar_in_model_input
        tool_names = {tool.name for tool in info.function_tools}
        assert {"get_profile_picture", "generate_image"} <= tool_names
        last_parts = messages[-1].parts
        for part in last_parts:
            if (
                isinstance(part, UserPromptPart)
                and not isinstance(part.content, str)
                and BinaryContent(data=avatar_bytes, media_type="image/jpeg") in part.content
            ):
                saw_avatar_in_model_input = True
        for part in last_parts:
            if isinstance(part, ToolReturnPart) and part.tool_name == "generate_image":
                return ModelResponse(parts=[TextPart("Here is your cyberpunk samurai portrait!")])
            if isinstance(part, ToolReturnPart) and part.tool_name == "get_profile_picture":
                assert "ref_1" in str(part.content)
                return ModelResponse(
                    parts=[
                        ToolCallPart(
                            "generate_image",
                            {"prompt": "Cyberpunk samurai portrait", "reference_ids": ["ref_1"]},
                            tool_call_id="gen",
                        )
                    ]
                )
        arguments = {}
        if reply_to_author:
            assert "an image depicting an identifiable speaker" in (info.instructions or "")
            prompt = next(part for part in last_parts if isinstance(part, UserPromptPart))
            author = re.search(
                r'<message id="m\d+" speaker_id="([A-Z]+)" context="reference">\s*<text>I like cyberpunk</text>',
                user_prompt_text(prompt.content) or "",
            )
            assert author is not None
            arguments["person"] = author[1]
        return ModelResponse(parts=[ToolCallPart("get_profile_picture", arguments, tool_call_id="pfp")])

    inline_replies: list[InputRichMessage] = []

    async def capture[Result](
        make_request: Callable[[Bot, TelegramMethod[Result]], Awaitable[Result]],
        bot: Bot,
        method: TelegramMethod[Result],
    ) -> Result:
        if isinstance(method, (SendRichMessage, EditMessageText)) and method.rich_message and method.rich_message.media:
            inline_replies.append(method.rich_message)
        return await make_request(bot, method)

    photo_size = PhotoSize(file_id="pfp_1", file_unique_id="u_1", width=640, height=640, file_size=len(avatar_bytes))
    profile_photos = AsyncMock(return_value=UserProfilePhotos(total_count=1, photos=[[photo_size]]))
    model = FunctionModel(respond, model_name="gpt-4o")
    plan = build_model_plan([AIModelCandidate(model=model, model_name=model.model_name, context_window_tokens=32000)])
    with ExitStack() as stack:
        _telegram_rich_response(test_client, stack, bind_bot=True)
        stack.enter_context(patch("src.telegram.modules.ai.agent_tools.image_generation.generate_image", provider))
        stack.enter_context(patch.object(test_client.bot, "get_user_profile_photos", profile_photos))
        stack.enter_context(
            patch.object(test_client.bot, "download", AsyncMock(return_value=BytesIO(avatar_bytes)))
        )
        stack.enter_context(patch("src.telegram.modules.ai.utils.ai_run.get_ai_model", return_value=model))
        stack.enter_context(
            patch(
                "src.telegram.modules.ai.utils.ai_chatbot_reply.get_chat_default_model_plan", AsyncMock(return_value=plan)
            )
        )
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.ai_quota.estimate_model_credit_cost", AsyncMock(return_value=0))
        )
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.ai_chatbot_reply.build_message_streamer", AsyncMock(return_value=None))
        )
        middleware = test_client.bot.session.middleware
        middleware.register(capture)
        stack.callback(middleware.unregister, capture)
        if reply_to_author:
            reply = MessageFactory.create(message_id=901, from_user=target_user, chat=group, text="I like cyberpunk")
            incoming = MessageFactory.create(
                message_id=902, from_user=user, chat=group, text="/ai Draw this person as a cyberpunk samurai"
            ).model_copy(
                update={
                    "entities": [MessageEntity(type="bot_command", offset=0, length=3)],
                    "reply_to_message": reply,
                }
            )
            await test_client.dispatcher.feed_update(bot=test_client.bot, update=Update(update_id=902, message=incoming))
        else:
            await test_client.send_command(command="ai", args="Draw me as a cyberpunk samurai", from_user=user, chat=group)

    profile_photos.assert_awaited_once_with(user_id=target_user.id, limit=1)
    assert saw_avatar_in_model_input is True
    provider.assert_awaited_once_with(
        "Cyberpunk samurai portrait",
        AIMode.support,
        redis=test_client.dispatcher.workflow_data["services"].redis,
        references=(ReferenceImage(data=avatar_bytes, media_type="image/jpeg"),),
    )
    assert len(inline_replies) == 1
    inline = inline_replies[0]
    assert inline.html is not None and inline.media is not None
    assert len(inline.media) == 1
    assert inline.media[0].id == "generated-image"
    assert isinstance(inline.media[0].media, InputMediaPhoto)
    assert isinstance(inline.media[0].media.media, BufferedInputFile)
    assert inline.media[0].media.media.data == generated_bytes


@pytest.mark.parametrize("scenario", ["current_photo", "replied_photo", "both_and_profile_picture"])
async def test_attached_and_replied_photos_forwarded_as_image_references(
    test_client: TestClient, scenario: str
) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat = await ChatModel.get_by_tid(group.id)
    assert chat is not None
    await AIModeModel.set_mode(chat, AIMode.support)
    await set_feature(test_client, "ai_moderation", False, chat_tid=group.id)
    await set_feature(test_client, "ai_chatbot_image_generation", True, chat_tid=group.id)
    await AIUsageModel(chat=chat, pro=True).insert()

    current_photo_bytes = b"\xff\xd8\xff\xe0current-attached-photo"
    replied_photo_bytes = b"\x89PNG\r\n\x1a\nreplied-attached-photo"
    avatar_bytes = b"\xff\xd8\xff\xe0avatar-photo"
    generated_bytes = b"\x89PNG\r\n\x1a\nedited-result"
    provider = AsyncMock(return_value=generated_bytes)

    file_bytes = {
        "current_file": current_photo_bytes,
        "replied_file": replied_photo_bytes,
        "avatar_file": avatar_bytes,
    }

    async def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        instructions = info.instructions or ""
        for part in messages[-1].parts:
            if isinstance(part, ToolReturnPart) and part.tool_name == "generate_image":
                return ModelResponse(parts=[TextPart("Edited image ready.")])
            if isinstance(part, ToolReturnPart) and part.tool_name == "get_profile_picture":
                assert "ref_3" in str(part.content)
                return ModelResponse(
                    parts=[
                        ToolCallPart(
                            "generate_image",
                            {"prompt": "Combine all three", "reference_ids": ["ref_1", "ref_2", "ref_3"]},
                            tool_call_id="gen",
                        )
                    ]
                )
        if scenario == "current_photo":
            assert "ref_1 (current message image)" in instructions
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        "generate_image",
                        {"prompt": "Watercolor style", "reference_ids": ["ref_1"]},
                        tool_call_id="gen",
                    )
                ]
            )
        if scenario == "replied_photo":
            assert "ref_1 (replied-to message image)" in instructions
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        "generate_image",
                        {"prompt": "Add sunglasses", "reference_ids": ["ref_1"]},
                        tool_call_id="gen",
                    )
                ]
            )
        assert "ref_1 (replied-to message image), ref_2 (current message image)" in instructions
        return ModelResponse(parts=[ToolCallPart("get_profile_picture", {}, tool_call_id="pfp")])

    inline_replies: list[InputRichMessage] = []

    async def capture[Result](
        make_request: Callable[[Bot, TelegramMethod[Result]], Awaitable[Result]],
        bot: Bot,
        method: TelegramMethod[Result],
    ) -> Result:
        if isinstance(method, (SendRichMessage, EditMessageText)) and method.rich_message and method.rich_message.media:
            inline_replies.append(method.rich_message)
        return await make_request(bot, method)

    replied_photo = PhotoSize(
        file_id="replied_file", file_unique_id="u_rep", width=512, height=512, file_size=len(replied_photo_bytes)
    )
    current_photo = PhotoSize(
        file_id="current_file", file_unique_id="u_cur", width=512, height=512, file_size=len(current_photo_bytes)
    )
    avatar_photo = PhotoSize(
        file_id="avatar_file", file_unique_id="u_ava", width=512, height=512, file_size=len(avatar_bytes)
    )
    reply_message = MessageFactory.create(
        message_id=901,
        from_user=user,
        chat=group,
        text="Original photo",
    ).model_copy(update={"text": None, "caption": "Original photo", "photo": [replied_photo]})
    bot_command = [MessageEntity(type="bot_command", offset=0, length=3)]
    base_incoming = MessageFactory.create(message_id=902, from_user=user, chat=group, text="/ai")
    if scenario == "current_photo":
        incoming = base_incoming.model_copy(
            update={
                "text": None,
                "caption": "/ai Watercolor style",
                "caption_entities": bot_command,
                "photo": [current_photo],
            }
        )
    elif scenario == "replied_photo":
        incoming = base_incoming.model_copy(
            update={
                "text": "/ai Add sunglasses",
                "entities": bot_command,
                "reply_to_message": reply_message,
            }
        )
    else:
        incoming = base_incoming.model_copy(
            update={
                "text": None,
                "caption": "/ai Combine these with my profile pic",
                "caption_entities": bot_command,
                "photo": [current_photo],
                "reply_to_message": reply_message,
            }
        )
    model = FunctionModel(respond, model_name="gpt-4o")
    plan = build_model_plan([AIModelCandidate(model=model, model_name=model.model_name, context_window_tokens=32000)])
    with ExitStack() as stack:
        _telegram_rich_response(test_client, stack, bind_bot=True)
        stack.enter_context(patch("src.telegram.modules.ai.agent_tools.image_generation.generate_image", provider))
        stack.enter_context(
            patch.object(
                test_client.bot,
                "get_user_profile_photos",
                AsyncMock(return_value=UserProfilePhotos(total_count=1, photos=[[avatar_photo]])),
            )
        )
        stack.enter_context(
            patch.object(
                test_client.bot,
                "download",
                AsyncMock(side_effect=lambda file_id: BytesIO(file_bytes[file_id])),
            )
        )
        stack.enter_context(patch("src.telegram.modules.ai.utils.ai_run.get_ai_model", return_value=model))
        stack.enter_context(
            patch(
                "src.telegram.modules.ai.utils.ai_chatbot_reply.get_chat_default_model_plan", AsyncMock(return_value=plan)
            )
        )
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.ai_quota.estimate_model_credit_cost", AsyncMock(return_value=0))
        )
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.ai_chatbot_reply.build_message_streamer", AsyncMock(return_value=None))
        )
        middleware = test_client.bot.session.middleware
        middleware.register(capture)
        stack.callback(middleware.unregister, capture)
        await test_client.dispatcher.feed_update(bot=test_client.bot, update=Update(update_id=902, message=incoming))

    expected_refs = {
        "current_photo": (ReferenceImage(data=current_photo_bytes, media_type="image/jpeg"),),
        "replied_photo": (ReferenceImage(data=replied_photo_bytes, media_type="image/png"),),
        "both_and_profile_picture": (
            ReferenceImage(data=replied_photo_bytes, media_type="image/png"),
            ReferenceImage(data=current_photo_bytes, media_type="image/jpeg"),
            ReferenceImage(data=avatar_bytes, media_type="image/jpeg"),
        ),
    }[scenario]
    assert provider.await_count == 1
    assert provider.await_args.kwargs["references"] == expected_refs
    assert len(inline_replies) == 1
    inline = inline_replies[0]
    assert inline.media is not None and len(inline.media) == 1
    assert inline.media[0].id == "generated-image"
    assert isinstance(inline.media[0].media, InputMediaPhoto)
    assert isinstance(inline.media[0].media.media, BufferedInputFile)
    assert inline.media[0].media.media.data == generated_bytes


@pytest.mark.parametrize("operator", [False, True])
async def test_pro_entitlement_operator_permissions(test_client: TestClient, operator: bool) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat = await ChatModel.get_by_tid(group.id)
    assert chat is not None
    with patch.object(CONFIG, "operators", [user.id] if operator else []):
        await test_client.send_command(command="op_ai_pro", args="yes", from_user=user, chat=group)
        assert await AIUsageModel.is_pro(chat.iid) is operator
        if operator:
            await test_client.send_command(command="op_ai_pro", args="no", from_user=user, chat=group)
            assert not await AIUsageModel.is_pro(chat.iid)


async def test_pro_entitlement_rejects_invalid_argument(test_client: TestClient) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat = await ChatModel.get_by_tid(group.id)
    assert chat is not None
    with patch.object(CONFIG, "operators", [user.id]):
        await test_client.send_command(command="op_ai_pro", args="invalid", from_user=user, chat=group)
    assert not await AIUsageModel.is_pro(chat.iid)
