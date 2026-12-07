from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from aiogram import Bot
from aiogram.types import Chat, Message, User
from beanie import PydanticObjectId
from pydantic_ai import Agent, UsageLimits
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, DeltaToolCalls, FunctionModel

from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from src.telegram.modules.ai.agent_tools import image_generation as image_tool
from src.telegram.modules.ai.utils import ai_chatbot_reply as chatbot_reply
from src.telegram.modules.ai.utils import ai_run, chatbot_agent
from src.telegram.modules.ai.utils.ai_run import AIRequestOptions
from src.telegram.modules.ai.utils.ai_tool_context import SophieAIToolContext
from src.telegram.modules.ai.utils.chatbot_agent import ChatbotRunConfig
from src.telegram.modules.ai.utils.delivery.chatbot_streaming import ChatbotMessageStreamer
from src.telegram.modules.ai.utils.models.ai_model_plan import AIModelCandidate, AIModelPlan
from src.telegram.services.application import ApplicationServices

FAILURE_TEXT = "Image generation failed. No photo was generated."
PREFACE = "I will use softer phrasing and generate it."
REFUSAL = "I cannot help with that request; try asking differently."
BLOCKED_RESPONSES = {
    "mode": "Image generation is not available in this chat mode.",
    "flag": "Image generation is not enabled for this chat.",
    "pro": "Image generation requires Pro for this chat.",
}


@pytest.mark.parametrize("stream_backoff", [None, 0, 60])
@pytest.mark.parametrize("outcome", ["failure", "invalid_image", "success", "no_attempt", "mode", "flag", "pro"])
async def test_image_reply_lifecycle(
    monkeypatch: pytest.MonkeyPatch,
    test_services: ApplicationServices,
    outcome: str,
    stream_backoff: int | None,
) -> None:
    """Use the real tool loop and delivery, with offline model and Telegram transports."""
    async with Bot("123456:TEST") as bot:
        source = Message(
            message_id=1,
            date=datetime.now(UTC),
            chat=Chat(id=123, type="private"),
            from_user=User(id=321, first_name="User", is_bot=False),
            text="Draw a picture",
        ).as_(bot)
        sent = source.model_copy(update={"message_id": 2}).as_(bot)
        streamer = (
            ChatbotMessageStreamer(source, "Thinking...", stream_backoff, redis=test_services.redis)
            if stream_backoff is not None
            else None
        )
        if streamer is not None:
            streamer.response_message = sent

        model_calls = 0

        def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
            nonlocal model_calls
            model_calls += 1
            if outcome == "no_attempt":
                return ModelResponse(parts=[TextPart("Normal answer")])
            returns = [part for message in messages for part in message.parts if isinstance(part, ToolReturnPart)]
            if not returns:
                return ModelResponse(
                    parts=[TextPart(PREFACE), ToolCallPart("generate_image", {"prompt": "a picture"}, "image-1")]
                )
            assert len(returns) == 1
            if outcome in {"failure", "invalid_image"}:
                assert "No photo was generated" in str(returns[0].content)
                return ModelResponse(parts=[TextPart(REFUSAL)])
            if outcome in BLOCKED_RESPONSES:
                assert returns[0].content == BLOCKED_RESPONSES[outcome]
                return ModelResponse(parts=[TextPart(BLOCKED_RESPONSES[outcome])])
            return ModelResponse(parts=[TextPart("Here is your picture.")])

        async def stream(messages: list[ModelMessage], info: AgentInfo) -> AsyncIterator[str | DeltaToolCalls]:
            for part_index, part in enumerate(respond(messages, info).parts):
                if isinstance(part, TextPart):
                    yield part.content
                elif isinstance(part, ToolCallPart):
                    yield {
                        part_index: DeltaToolCall(
                            name=part.tool_name, json_args=part.args_as_json_str(), tool_call_id=part.tool_call_id
                        )
                    }

        model = FunctionModel(respond, stream_function=stream)
        plan = AIModelPlan((AIModelCandidate(model=model, model_name=model.model_name, context_window_tokens=32768),))
        agent = Agent[SophieAIToolContext, str](model, tools=[image_tool.generate_image_tool])
        config = ChatbotRunConfig(agent, UsageLimits(request_limit=3), AIRequestOptions())
        history = SimpleNamespace(
            prompt="Draw a picture",
            message_history=[],
            mention_speaker_names=(),
            message_author_tids=frozenset({321}),
            restore_speaker_references=lambda text: text,
            speaker_reference=lambda user_tid: "AA",
            abort=AsyncMock(),
            finish_run=AsyncMock(),
        )
        connection = SimpleNamespace(tid=123, db_model=SimpleNamespace(iid=PydanticObjectId(), tid=123))
        monkeypatch.setattr(chatbot_reply, "_resolve_model_plan", AsyncMock(return_value=plan))
        monkeypatch.setattr(chatbot_reply, "prepare_chatbot_history", AsyncMock(return_value=history))
        monkeypatch.setattr(chatbot_reply, "build_message_streamer", AsyncMock(return_value=streamer))
        monkeypatch.setattr(chatbot_reply, "resolve_chat_service_tier", AsyncMock(return_value=None))
        monkeypatch.setattr(chatbot_reply, "build_chatbot_header", AsyncMock(return_value=None))
        monkeypatch.setattr(chatbot_reply, "should_offer_help_mode", AsyncMock(return_value=False))
        monkeypatch.setattr(
            chatbot_reply, "is_enabled", AsyncMock(side_effect=lambda name, **kwargs: name == "ai_chatbot")
        )
        monkeypatch.setattr(chatbot_agent, "_build_chatbot_run_config", AsyncMock(return_value=config))
        monkeypatch.setattr(chatbot_agent, "charge_ai_usage", AsyncMock())
        monkeypatch.setattr(ai_run, "_last_resort_candidate", lambda candidates: None)
        monkeypatch.setattr(ai_run, "_STREAM_DEBOUNCE_SECONDS", 0)
        monkeypatch.setattr(image_tool, "is_enabled", AsyncMock(return_value=outcome != "flag"))
        monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=outcome != "pro"))
        request = httpx.Request("POST", "https://example.test/images")
        response = httpx.Response(400, request=request, json={"error": {"message": "Moderation refusal"}})
        provider = AsyncMock(
            return_value=b"\x89PNG\r\n\x1a\nphoto",
            side_effect=(
                httpx.HTTPStatusError("Moderation refusal", request=request, response=response)
                if outcome == "failure"
                else ValueError("Invalid image data")
                if outcome == "invalid_image"
                else None
            ),
        )
        monkeypatch.setattr(image_tool, "generate_image", provider)
        monkeypatch.setattr(image_tool.log, "warning", MagicMock())
        telegram = AsyncMock(return_value=sent)
        with patch.object(bot.session, "make_request", telegram):
            async with asyncio.timeout(10):
                final = await chatbot_reply.ai_chatbot_reply(
                    source,
                    connection,
                    services=test_services,
                    mode=AIMode.sophie_help if outcome == "mode" else AIMode.support,
                )

        assert final.message_id == sent.message_id
        final_method = telegram.await_args.args[1]
        final_html = final_method.rich_message.html
        cached = history.finish_run.await_args.kwargs["cached_message"]
        if outcome in {"failure", "invalid_image"}:
            assert final_html == f"<p>{FAILURE_TEXT}</p>"
            assert cached.text == f"<p>{FAILURE_TEXT}</p>"
            assert PREFACE not in final_html and REFUSAL not in final_html
            assert not final_method.rich_message.media
        elif outcome == "success":
            assert "Here is your picture." in final_html
            assert final_method.rich_message.media
            assert FAILURE_TEXT not in final_html
            assert "Here is your picture." in cached.text
        elif outcome in BLOCKED_RESPONSES:
            assert BLOCKED_RESPONSES[outcome] in final_html
            assert cached.text == final_html
            assert FAILURE_TEXT not in final_html
            assert not final_method.rich_message.media
        else:
            assert final_html == "<p>Normal answer</p>"
            assert cached.text == "<p>Normal answer</p>"
        assert provider.await_count == (1 if outcome in {"failure", "invalid_image", "success"} else 0)
        assert model_calls == (1 if outcome == "no_attempt" else 2)
        if streamer is not None:
            assert streamer.final_message_sent
            assert streamer._pending_update_task is None
            if outcome != "no_attempt":
                assert any(PREFACE in call.args[1].rich_message.html for call in telegram.await_args_list[:-1])
