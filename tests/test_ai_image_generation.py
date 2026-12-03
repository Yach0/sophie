from __future__ import annotations

import json
from base64 import b64encode
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SendPhoto
from beanie import PydanticObjectId

from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose, AIProviderKind
from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from sophie_bot.modules.ai.agent_tools import image_generation as image_tool
from sophie_bot.modules.ai.utils import chatbot_agent, image_generation
from sophie_bot.modules.ai.utils.ai_catalog import AICatalog, CatalogModel, CatalogProvider, ResolvedRole
from sophie_bot.modules.ai.utils.ai_tool_context import SophieAIToolContext
from sophie_bot.modules.ai.utils.image_generation import ImageGenerationSession
from sophie_bot.utils.ai_features import AI_FEATURE_CHATBOT
from tests.test_ai_quota_usage import _create_chat


async def test_pro_defaults_for_missing_new_and_legacy_usage(db_init: object) -> None:
    chat = await _create_chat(-10071001, "Images")
    assert not await AIUsageModel.is_pro(chat.iid)
    usage = await AIUsageModel.get_or_create_usage(chat.iid)
    assert usage is not None and usage.pro is False
    await usage.insert()
    collection = AIUsageModel.get_pymongo_collection()
    await collection.update_one({"_id": usage.id}, {"$unset": {"pro": ""}})
    assert not await AIUsageModel.is_pro(chat.iid)
    await collection.update_one({"_id": usage.id}, {"$set": {"pro": True}})
    assert await AIUsageModel.is_pro(chat.iid)
    assert not await AIUsageModel.is_pro(PydanticObjectId())


def _context() -> SophieAIToolContext:
    return SophieAIToolContext(
        connection=SimpleNamespace(),
        chat_tid=123,
        chat_iid=PydanticObjectId(),
        services=SimpleNamespace(redis=object()),
        user_text="Draw a cat",
        user_tid=321,
        image_generation=ImageGenerationSession(AsyncMock()),
    )


@pytest.mark.parametrize("pro", [False, True])
async def test_direct_tool_rechecks_pro_before_provider(monkeypatch: pytest.MonkeyPatch, pro: bool) -> None:
    context = _context()
    entitlement = AsyncMock(return_value=pro)
    provider = AsyncMock(return_value=b"photo")
    monkeypatch.setattr(AIUsageModel, "is_pro", entitlement)
    monkeypatch.setattr(image_tool, "generate_image", provider)
    result = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat")
    entitlement.assert_awaited_once_with(context.chat_iid)
    assert context.image_generation is not None
    if pro:
        provider.assert_awaited_once_with("a cat", context.mode, redis=context.services.redis)
        context.image_generation.deliver.assert_awaited_once_with(b"photo")
        assert "delivered" in result
    else:
        provider.assert_not_called()
        context.image_generation.deliver.assert_not_called()
        assert "requires Pro" in result
    assert "b'photo'" not in result


@pytest.mark.parametrize("background", [True, False])
async def test_tool_unavailable_without_foreground_capability(
    monkeypatch: pytest.MonkeyPatch, background: bool
) -> None:
    context = replace(_context(), image_generation=None) if background else replace(_context(), user_tid=None)
    provider = AsyncMock()
    monkeypatch.setattr(image_tool, "generate_image", provider)
    result = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat")
    assert "direct user request" in result
    provider.assert_not_called()


@pytest.mark.parametrize("failure", ["provider", "delivery"])
async def test_failure_does_not_retry_or_claim_delivery(monkeypatch: pytest.MonkeyPatch, failure: str) -> None:
    context = _context()
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=True))
    provider = AsyncMock(return_value=b"photo")
    if failure == "provider":
        provider.side_effect = httpx.ReadTimeout("timeout")
    else:
        context.image_generation.deliver.side_effect = TelegramBadRequest(SendPhoto(chat_id=123, photo="x"), "bad")
    monkeypatch.setattr(image_tool, "generate_image", provider)
    result = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat")
    assert "failed" in result or "could not deliver" in result
    second = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "another cat")
    assert "Do not retry" in second
    provider.assert_awaited_once()
    if failure == "provider":
        context.image_generation.deliver.assert_not_called()


@pytest.mark.parametrize("pro", [False, True])
@pytest.mark.parametrize("foreground", [False, True])
@pytest.mark.parametrize("base_tools", [False, True])
async def test_tool_exposure_requires_pro_and_foreground(
    monkeypatch: pytest.MonkeyPatch, pro: bool, foreground: bool, base_tools: bool
) -> None:
    context = _context()
    if not foreground:
        context = replace(context, image_generation=None, user_tid=None)
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=pro))
    monkeypatch.setattr(chatbot_agent, "is_enabled", AsyncMock(return_value=False))
    monkeypatch.setattr(chatbot_agent, "get_chatbot_tools", AsyncMock(return_value=[]))
    monkeypatch.setattr(chatbot_agent, "build_chatbot_usage_limits", AsyncMock())
    build = AsyncMock()
    # Config construction calls this synchronously; capture the actual selected tool list.
    captured: list[str] = []

    def capture_agent(model: object, tools: list, mode: AIMode, **kwargs: object) -> object:
        captured.extend(tool.name for tool in tools)
        return object()

    monkeypatch.setattr(chatbot_agent, "build_chatbot_agent", capture_agent)
    await chatbot_agent._build_chatbot_run_config(
        context,
        object(),
        SimpleNamespace(session_id="test", project_for_candidate=build),
        service_tier=None,
        use_base_tools=base_tools,
        mermaid_attachments=False,
    )
    assert ("generate_image" in captured) is (pro and foreground)


def _catalog() -> AICatalog:
    provider = CatalogProvider("openrouter", AIProviderKind.openrouter, None, "test-key")
    model = CatalogModel("image", provider, "bytedance-seed/seedream-4.5", False, {"history": "never send"})
    return AICatalog(
        models={"image": model},
        roles={(AIMode.support, AIModelPurpose.image_generation): (ResolvedRole("image", None, None),)},
    )


@pytest.mark.parametrize("response_kind", ["valid", "empty", "bad_base64", "svg", "http_error", "invalid_json"])
async def test_documented_image_endpoint_prompt_only_and_invalid_responses(
    monkeypatch: pytest.MonkeyPatch, response_kind: str
) -> None:
    encoded = b64encode(b"image-bytes").decode()
    payload = {"data": [{"b64_json": encoded, "media_type": "image/png"}]}
    if response_kind == "empty":
        payload = {"data": []}
    elif response_kind == "bad_base64":
        payload["data"][0]["b64_json"] = "%%%"
    elif response_kind == "svg":
        payload["data"][0]["media_type"] = "image/svg+xml"
    calls: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert str(request.url) == "https://openrouter.ai/api/v1/images"
        assert request.headers["authorization"] == "Bearer test-key"
        assert json.loads(request.content) == {
            "model": "bytedance-seed/seedream-4.5",
            "prompt": "a cat",
            "n": 1,
            "response_format": "b64_json",
        }
        if response_kind == "invalid_json":
            return httpx.Response(200, content=b"invalid")
        return httpx.Response(503 if response_kind == "http_error" else 200, json=payload)

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(image_generation.httpx, "AsyncClient", lambda **kwargs: client)
    monkeypatch.setattr(image_generation, "get_catalog", AsyncMock(return_value=_catalog()))
    if response_kind == "valid":
        assert await image_generation.generate_image("a cat", AIMode.support, redis=object()) == b"image-bytes"
    else:
        with pytest.raises((ValueError, httpx.HTTPError)):
            await image_generation.generate_image("a cat", AIMode.support, redis=object())
    assert len(calls) == 1


async def test_usage_accounting_preserves_concurrent_pro_revocation(
    db_init: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    chat = await _create_chat(-10071002, "Concurrent entitlement")
    stale = AIUsageModel(chat=chat, pro=True)
    await stale.insert()
    await AIUsageModel.get_pymongo_collection().update_one({"_id": stale.id}, {"$set": {"pro": False}})
    monkeypatch.setattr(AIUsageModel, "get_or_create_usage", AsyncMock(return_value=stale))
    await AIUsageModel.record_feature_consumption(chat.iid, AI_FEATURE_CHATBOT, 1)
    assert not await AIUsageModel.is_pro(chat.iid)
    assert await AIUsageModel.get_today(chat.iid) == 1


@pytest.mark.parametrize("misconfiguration", ["no_role", "wrong_kind", "missing_key"])
async def test_missing_image_configuration_never_calls_http(
    monkeypatch: pytest.MonkeyPatch, misconfiguration: str
) -> None:
    current = _catalog()
    model = current.models["image"]
    if misconfiguration == "no_role":
        current = replace(current, roles={})
    elif misconfiguration == "wrong_kind":
        model = replace(model, provider=replace(model.provider, kind=AIProviderKind.openai_compatible))
        current = replace(current, models={"image": model})
    else:
        model = replace(model, provider=replace(model.provider, api_key=""))
        current = replace(current, models={"image": model})
    client = AsyncMock()
    monkeypatch.setattr(image_generation, "get_catalog", AsyncMock(return_value=current))
    monkeypatch.setattr(image_generation.httpx, "AsyncClient", client)
    with pytest.raises(ValueError):
        await image_generation.generate_image("a cat", AIMode.support, redis=object())
    client.assert_not_called()


@pytest.mark.parametrize("prompt", ["", "   ", "cat" * 1400])
async def test_invalid_prompt_does_not_call_provider(monkeypatch: pytest.MonkeyPatch, prompt: str) -> None:
    provider = AsyncMock()
    monkeypatch.setattr(image_tool, "generate_image", provider)
    result = await image_tool.generate_image_for_user(SimpleNamespace(deps=_context()), prompt)
    assert "4000 characters" in result
    provider.assert_not_called()
