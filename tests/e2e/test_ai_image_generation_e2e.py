from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import ExitStack
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SendPhoto, TelegramMethod
from aiogram.types import BufferedInputFile
from aiogram_test_framework import TestClient
from aiogram_test_framework.factories import ChatFactory
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from sophie_bot.config import CONFIG
from sophie_bot.db.models import ChatModel
from sophie_bot.db.models.ai.ai_mode import AIMode, AIModeModel
from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from sophie_bot.modules.ai.utils.ai_model_plan import AIModelCandidate, build_model_plan
from sophie_bot.modules.ai.utils.cache_messages import get_cached_messages
from tests.e2e.helpers import create_test_user_and_group, set_feature
from tests.e2e.test_ai_filter_reply_pipeline import _telegram_rich_response
from tests.utils.ai_tokenizers import bundled_test_tokenizers  # noqa: F401


@pytest.mark.parametrize("trigger", ["command", "pm"])
@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize(
    "outcome", ["success", "free", "flag_disabled", "provider_failure", "delivery_failure", "revoked"]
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

    async def capture[Result](
        make_request: Callable[[Bot, TelegramMethod[Result]], Awaitable[Result]],
        bot: Bot,
        method: TelegramMethod[Result],
    ) -> Result:
        if isinstance(method, SendPhoto):
            photos.append(method)
            if outcome == "delivery_failure":
                raise TelegramBadRequest(method, "photo rejected")
        return await make_request(bot, method)

    model = FunctionModel(respond, stream_function=stream, model_name="gpt-4o")
    plan = build_model_plan([AIModelCandidate(model=model, model_name=model.model_name, context_window_tokens=32000)])
    with ExitStack() as stack:
        _telegram_rich_response(test_client, stack, bind_bot=True)
        stack.enter_context(patch("sophie_bot.modules.ai.agent_tools.image_generation.generate_image", provider))
        stack.enter_context(patch("sophie_bot.modules.ai.utils.ai_run.get_ai_model", return_value=model))
        stack.enter_context(
            patch(
                "sophie_bot.modules.ai.utils.ai_chatbot_reply.get_chat_default_model_plan", AsyncMock(return_value=plan)
            )
        )
        stack.enter_context(
            patch("sophie_bot.modules.ai.utils.ai_quota.estimate_model_credit_cost", AsyncMock(return_value=0))
        )
        stack.enter_context(patch.object(test_client.bot, "send_chat_action", AsyncMock(return_value=True)))
        if not streaming:
            stack.enter_context(
                patch(
                    "sophie_bot.modules.ai.utils.ai_chatbot_reply.build_message_streamer", AsyncMock(return_value=None)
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

    final_html = [request.params["rich_message"]["html"] for request in requests if "rich_message" in request.params][
        -1
    ]
    if outcome == "success":
        assert "photo was delivered" in final_html
    elif outcome in {"free", "flag_disabled"}:
        assert "unavailable" in final_html
    elif outcome == "revoked":
        assert "requires Pro" in final_html
    else:
        assert "failed" in final_html or "could not deliver" in final_html
    assert len(photos) == (1 if outcome in {"success", "delivery_failure"} else 0)
    if photos:
        assert photos[0].chat_id == group.id
        assert photos[0].reply_parameters is not None
        assert isinstance(photos[0].photo, BufferedInputFile)
        assert photos[0].photo.data == photo_bytes
    if outcome in {"free", "flag_disabled", "revoked"}:
        provider.assert_not_called()
    else:
        provider.assert_awaited_once_with(
            "a watercolor fox", expected_mode, redis=test_client.dispatcher.workflow_data["services"].redis
        )
    assert photo_bytes.decode() not in repr(model_messages)
    cached = await get_cached_messages(group.id, redis=test_client.dispatcher.workflow_data["services"].redis)
    assert photo_bytes.decode() not in repr(cached)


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
