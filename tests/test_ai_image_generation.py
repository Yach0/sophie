from __future__ import annotations

import asyncio
import json
from base64 import b64encode
from dataclasses import replace
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from aiogram.enums import ChatMemberStatus
from aiogram.types import PhotoSize, UserProfilePhotos
from beanie import PydanticObjectId
from pydantic_ai import BinaryContent, ToolReturn
from pydantic_ai.messages import ModelRequest, ModelResponse, TextContent, TextPart, UserPromptPart
from pydantic_ai.models.test import TestModel
from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError

from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose, AIProviderKind
from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.utils.ai_features import AI_FEATURE_CHATBOT
from src.telegram.modules.ai.agent_tools import image_generation as image_tool
from src.telegram.modules.ai.agent_tools import profile_picture as profile_picture_tool
from src.telegram.modules.ai.utils import chatbot_agent
from src.telegram.modules.ai.utils.ai_tool_context import SophieAIToolContext
from src.telegram.modules.ai.utils.media import image_generation
from src.telegram.modules.ai.utils.media.image_generation import ImageGenerationSession, ReferenceImage
from src.telegram.modules.ai.utils.models.ai_catalog import AICatalog, CatalogModel, CatalogProvider, ResolvedRole
from src.telegram.modules.ai.utils.modern_context import ModernContext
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
        image_generation=ImageGenerationSession(),
    )


@pytest.mark.parametrize("flag_enabled", [False, True])
@pytest.mark.parametrize("pro", [False, True])
async def test_direct_tool_rechecks_flag_and_pro_before_provider(
    monkeypatch: pytest.MonkeyPatch, flag_enabled: bool, pro: bool
) -> None:
    context = _context()
    flag = AsyncMock(return_value=flag_enabled)
    entitlement = AsyncMock(return_value=pro)
    provider = AsyncMock(return_value=b"photo")
    monkeypatch.setattr(image_tool, "is_enabled", flag)
    monkeypatch.setattr(AIUsageModel, "is_pro", entitlement)
    monkeypatch.setattr(image_tool, "generate_image", provider)
    result = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat")
    flag.assert_awaited_once_with(
        "ai_chatbot_image_generation", chat_tid=context.chat_tid, redis=context.services.redis
    )
    assert context.image_generation is not None
    assert context.image_generation.attempted
    assert not context.image_generation.generation_failed
    if not flag_enabled:
        entitlement.assert_not_called()
        provider.assert_not_called()
        assert context.image_generation.photo is None
        assert "not enabled" in result
    elif pro:
        entitlement.assert_awaited_once_with(context.chat_iid)
        provider.assert_awaited_once_with("a cat", context.mode, redis=context.services.redis, references=())
        assert context.image_generation.photo is not None
        assert context.image_generation.photo.upload.id == "generated-image"
        assert context.image_generation.photo.upload.data == b"photo"
        assert context.image_generation.photo.upload.filename == "sophie-image.png"
        assert "attached inline" in result
    else:
        entitlement.assert_awaited_once_with(context.chat_iid)
        provider.assert_not_called()
        assert context.image_generation.photo is None
        assert "requires Pro" in result
    assert "b'photo'" not in result


@pytest.mark.parametrize(
    ("raw_bytes", "expected_filename"),
    [
        (b"\x89PNG\r\n\x1a\npayload", "sophie-image.png"),
        (b"\xff\xd8\xff\xe0jpeg", "sophie-image.jpg"),
        (b"RIFF\x00\x00\x00\x00WEBPdata", "sophie-image.webp"),
    ],
)
def test_build_generated_upload_photo_detects_filename(raw_bytes: bytes, expected_filename: str) -> None:
    photo = image_generation.build_generated_upload_photo(raw_bytes)
    assert photo.upload.id == "generated-image"
    assert photo.upload.data == raw_bytes
    assert photo.upload.filename == expected_filename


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


async def test_provider_failure_does_not_retry_or_attach_photo(monkeypatch: pytest.MonkeyPatch) -> None:
    context = _context()
    monkeypatch.setattr(image_tool, "is_enabled", AsyncMock(return_value=True))
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=True))
    provider = AsyncMock(side_effect=httpx.ReadTimeout("timeout"))
    monkeypatch.setattr(image_tool, "generate_image", provider)
    result = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat")
    assert "failed" in result
    assert context.image_generation is not None
    assert context.image_generation.photo is None
    assert context.image_generation.generation_failed
    second = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "another cat")
    assert "Do not retry" in second
    provider.assert_awaited_once()


@pytest.mark.parametrize("blocked", [False, True])
@pytest.mark.parametrize("eligibility_check", ["flag", "pro"])
async def test_image_attempt_is_claimed_before_awaiting_eligibility(
    monkeypatch: pytest.MonkeyPatch, blocked: bool, eligibility_check: str
) -> None:
    context = _context()
    checking_eligibility = asyncio.Event()
    resume_check = asyncio.Event()

    async def check_eligibility(*args: object, **kwargs: object) -> bool:
        checking_eligibility.set()
        await resume_check.wait()
        return not blocked

    monkeypatch.setattr(
        image_tool, "is_enabled", check_eligibility if eligibility_check == "flag" else AsyncMock(return_value=True)
    )
    monkeypatch.setattr(
        AIUsageModel, "is_pro", check_eligibility if eligibility_check == "pro" else AsyncMock(return_value=True)
    )
    provider = AsyncMock(return_value=b"photo")
    monkeypatch.setattr(image_tool, "generate_image", provider)
    async with asyncio.timeout(5):
        async with asyncio.TaskGroup() as tasks:
            first = tasks.create_task(image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat"))
            await checking_eligibility.wait()
            second = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "another cat")
            assert "Do not retry" in second
            provider.assert_not_awaited()
            resume_check.set()
    assert context.image_generation is not None
    assert context.image_generation.attempted
    assert not context.image_generation.generation_failed
    if blocked:
        assert ("not enabled" if eligibility_check == "flag" else "requires Pro") in first.result()
        provider.assert_not_awaited()
    else:
        assert "attached inline" in first.result()
        provider.assert_awaited_once()
    third = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "yet another cat")
    assert "Do not retry" in third
    assert provider.await_count == (0 if blocked else 1)


async def test_mode_refusal_claims_attempt_without_marking_generation_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    context = replace(_context(), mode=AIMode.sophie_help)
    flag = AsyncMock(return_value=True)
    entitlement = AsyncMock(return_value=True)
    provider = AsyncMock()
    monkeypatch.setattr(image_tool, "is_enabled", flag)
    monkeypatch.setattr(AIUsageModel, "is_pro", entitlement)
    monkeypatch.setattr(image_tool, "generate_image", provider)

    result = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat")

    assert result == "Image generation is not available in this chat mode."
    assert context.image_generation is not None
    assert context.image_generation.attempted
    assert not context.image_generation.generation_failed
    assert context.image_generation.photo is None
    second = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "another cat")
    assert "Do not retry" in second
    flag.assert_not_awaited()
    entitlement.assert_not_awaited()
    provider.assert_not_awaited()


@pytest.mark.parametrize("flag_enabled", [False, True])
@pytest.mark.parametrize("pro", [False, True])
@pytest.mark.parametrize("foreground", [False, True])
@pytest.mark.parametrize("base_tools", [False, True])
async def test_tool_and_prompt_exposure_require_flag_pro_and_foreground(
    monkeypatch: pytest.MonkeyPatch, flag_enabled: bool, pro: bool, foreground: bool, base_tools: bool
) -> None:
    context = _context()
    if not foreground:
        context = replace(context, image_generation=None, user_tid=None)
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=pro))

    async def fake_is_enabled(feature: str, **kwargs: object) -> bool:
        return flag_enabled if feature == "ai_chatbot_image_generation" else False

    monkeypatch.setattr(chatbot_agent, "is_enabled", fake_is_enabled)
    monkeypatch.setattr(chatbot_agent, "get_chatbot_tools", AsyncMock(return_value=[]))
    monkeypatch.setattr(chatbot_agent, "build_chatbot_usage_limits", AsyncMock())
    project = AsyncMock()
    run_config = await chatbot_agent._build_chatbot_run_config(
        context,
        TestModel(),
        SimpleNamespace(
            session_id="test",
            instructions="Base instructions.",
            prompt=[],
            project_for_candidate=project,
        ),
        service_tier=None,
        use_base_tools=base_tools,
        mermaid_attachments=False,
    )
    expected = flag_enabled and pro and foreground
    tool_names = set(run_config.agent._function_toolset.tools)
    instructions = "\n".join(str(item.instruction) for item in run_config.agent._instructions)
    assert ("generate_image" in tool_names) is expected
    assert ("get_profile_picture" in tool_names) is expected
    assert ("generate_image" in instructions) is expected
    assert ("get_profile_picture" in instructions) is expected


def _catalog(extra_params: dict[str, object] | None = None) -> AICatalog:
    provider = CatalogProvider("openrouter", AIProviderKind.openrouter, None, "test-key")
    model = CatalogModel("image", provider, "bytedance-seed/seedream-4.5", False, extra_params)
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


async def test_usage_accounting_preserves_concurrent_pro_revocation(db_init: object) -> None:
    chat = await _create_chat(-10071002, "Concurrent entitlement")
    usage = AIUsageModel(chat=chat, pro=True)
    await usage.insert()
    await AIUsageModel.set_pro(chat.iid, False)
    await AIUsageModel.record_feature_consumption(chat.iid, AI_FEATURE_CHATBOT, 1)
    assert not await AIUsageModel.is_pro(chat.iid)
    assert await AIUsageModel.get_today(chat.iid) == 1


async def test_ai_usage_unique_chat_index_and_concurrent_first_writes(db_init: object) -> None:
    chat_indexes = [
        index for index in AIUsageModel.Settings.indexes if index.document["key"] == {"chat.$id": ASCENDING}
    ]
    assert len(chat_indexes) == 1
    assert chat_indexes[0].document["unique"] is True

    collection = AIUsageModel.get_pymongo_collection()
    await collection.create_indexes(AIUsageModel.Settings.indexes)

    chat = await _create_chat(-10071003, "Concurrent first writes")
    other_chat = await _create_chat(-10071006, "Other chat")
    await asyncio.gather(
        AIUsageModel.record_feature_consumption(chat.iid, AI_FEATURE_CHATBOT, 2),
        AIUsageModel.record_feature_consumption(chat.iid, AI_FEATURE_CHATBOT, 3),
        AIUsageModel.set_pro(chat.iid, True),
        AIUsageModel.record_feature_consumption(other_chat.iid, AI_FEATURE_CHATBOT, 1),
    )
    assert await AIUsageModel.find(AIUsageModel.chat.id == chat.iid).count() == 1
    assert await AIUsageModel.is_pro(chat.iid) is True
    assert await AIUsageModel.get_today(chat.iid) == 2
    monthly_credits = await AIUsageModel.get_monthly_feature_credits(chat.iid)
    assert monthly_credits[AI_FEATURE_CHATBOT] == 5
    assert await AIUsageModel.get_today(other_chat.iid) == 1

    with pytest.raises(DuplicateKeyError):
        await AIUsageModel(chat=chat).insert()


async def test_ai_usage_recovers_from_duplicate_key_race_on_first_write(
    db_init: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    chat = await _create_chat(-10071004, "DuplicateKey recovery")
    query_class = type(AIUsageModel.find_one(AIUsageModel.chat.id == chat.iid))
    original_upsert = query_class.upsert

    async def racing_upsert(self: object, *args: object, **kwargs: object) -> object:
        if await AIUsageModel.find_one(AIUsageModel.chat.id == chat.iid) is None:
            await AIUsageModel(chat=chat, pro=True).insert()
        raise DuplicateKeyError("simulated concurrent insert")

    monkeypatch.setattr(query_class, "upsert", racing_upsert)
    await AIUsageModel.record_feature_consumption(chat.iid, AI_FEATURE_CHATBOT, 4)
    assert await AIUsageModel.find(AIUsageModel.chat.id == chat.iid).count() == 1
    assert await AIUsageModel.is_pro(chat.iid) is True
    assert await AIUsageModel.get_today(chat.iid) == 1

    chat_pro = await _create_chat(-10071005, "DuplicateKey set_pro recovery")

    async def racing_pro_upsert(self: object, *args: object, **kwargs: object) -> object:
        if await AIUsageModel.find_one(AIUsageModel.chat.id == chat_pro.iid) is None:
            await AIUsageModel(chat=chat_pro, pro=False).insert()
        raise DuplicateKeyError("simulated concurrent insert")

    monkeypatch.setattr(query_class, "upsert", racing_pro_upsert)
    updated = await AIUsageModel.set_pro(chat_pro.iid, True)
    assert updated is not None and updated.pro is True
    assert await AIUsageModel.is_pro(chat_pro.iid) is True
    monkeypatch.setattr(query_class, "upsert", original_upsert)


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


async def test_generate_image_sends_input_references_to_openrouter(monkeypatch: pytest.MonkeyPatch) -> None:
    avatar_bytes = b"\xff\xd8\xff\xe0avatar"
    encoded_out = b64encode(b"generated-bytes").decode()
    expected_data_url = f"data:image/jpeg;base64,{b64encode(avatar_bytes).decode()}"
    seen_payloads: list[dict[str, object]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen_payloads.append(json.loads(request.content))
        return httpx.Response(200, json={"data": [{"b64_json": encoded_out, "media_type": "image/png"}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(image_generation.httpx, "AsyncClient", lambda **kwargs: client)
    monkeypatch.setattr(image_generation, "get_catalog", AsyncMock(return_value=_catalog()))

    result = await image_generation.generate_image(
        "draw this person as a wizard",
        AIMode.support,
        redis=object(),
        references=(ReferenceImage(data=avatar_bytes, media_type="image/jpeg"),),
    )
    assert result == b"generated-bytes"
    assert seen_payloads == [
        {
            "model": "bytedance-seed/seedream-4.5",
            "prompt": "draw this person as a wizard",
            "n": 1,
            "response_format": "b64_json",
            "input_references": [{"type": "image_url", "image_url": {"url": expected_data_url}}],
        }
    ]


async def test_generate_image_tool_validates_and_forwards_reference_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    context = _context()
    assert context.image_generation is not None
    ref_id = context.image_generation.add_reference(321, b"\xff\xd8\xff\xe0avatar", "image/jpeg")
    monkeypatch.setattr(image_tool, "is_enabled", AsyncMock(return_value=True))
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=True))
    provider = AsyncMock(return_value=b"photo")
    monkeypatch.setattr(image_tool, "generate_image", provider)

    bad = await image_tool.generate_image_for_user(
        SimpleNamespace(deps=context), "a wizard", reference_ids=["ref_missing"]
    )
    assert "Unknown reference_id" in bad
    assert context.image_generation.attempted is False
    provider.assert_not_called()

    ok = await image_tool.generate_image_for_user(
        SimpleNamespace(deps=context), "a wizard", reference_ids=[ref_id, ref_id]
    )
    assert "attached inline" in ok
    provider.assert_awaited_once_with(
        "a wizard",
        context.mode,
        redis=context.services.redis,
        references=(ReferenceImage(data=b"\xff\xd8\xff\xe0avatar", media_type="image/jpeg"),),
    )


async def test_profile_picture_tool_resolves_self_speaker_and_group_member(
    db_init: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    alice = await ChatModel.upsert_user(
        SimpleNamespace(
            id=555, first_name="Alice", last_name=None, username="alice_dev", language_code="en", is_bot=False
        )
    )
    bob = await ChatModel.upsert_user(
        SimpleNamespace(id=777, first_name="Bob", last_name=None, username="bob_left", language_code="en", is_bot=False)
    )
    assert alice.type == ChatType.private and bob.type == ChatType.private

    avatar_jpeg = b"\xff\xd8\xff\xe0profile-avatar"
    photo = PhotoSize(file_id="pfp_big", file_unique_id="u1", width=640, height=640, file_size=len(avatar_jpeg))
    bot = SimpleNamespace(
        get_user_profile_photos=AsyncMock(return_value=UserProfilePhotos(total_count=1, photos=[[photo]])),
        download=AsyncMock(side_effect=lambda _file_id: BytesIO(avatar_jpeg)),
        get_chat_member=AsyncMock(
            side_effect=lambda _chat, uid: SimpleNamespace(
                status=ChatMemberStatus.MEMBER if uid == 555 else ChatMemberStatus.LEFT
            )
        ),
    )
    context = SophieAIToolContext(
        connection=SimpleNamespace(),
        chat_tid=-100999,
        chat_iid=PydanticObjectId(),
        services=SimpleNamespace(redis=object(), bot=bot),
        user_text="Show avatars",
        user_tid=321,
        speaker_reference_decoder=lambda value: {
            "[AA]": "tg://user?id=555",
            "[AB]": "tg://user?id=777",
            "[AC]": "tg://user?id=999",
        }.get(value, value),
        message_author_tids=frozenset({555, 777}),
        image_generation=ImageGenerationSession(),
    )
    monkeypatch.setattr(profile_picture_tool, "is_enabled", AsyncMock(return_value=True))
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=True))

    # 1. Self lookup
    self_result = await profile_picture_tool.get_profile_picture_for_user(SimpleNamespace(deps=context))
    assert isinstance(self_result, ToolReturn)
    assert "ref_1" in str(self_result.return_value)
    assert isinstance(self_result.content, list)
    assert BinaryContent(data=avatar_jpeg, media_type="image/jpeg") in self_result.content
    bot.get_user_profile_photos.assert_awaited_once_with(user_id=321, limit=1)

    # 2. Bare speaker alias "AA" -> decoded to 555 -> ref_2
    speaker_result = await profile_picture_tool.get_profile_picture_for_user(SimpleNamespace(deps=context), "AA")
    assert isinstance(speaker_result, ToolReturn)
    assert "ref_2" in str(speaker_result.return_value)
    assert bot.get_user_profile_photos.await_count == 2

    # 3. @username for same member reuses cached ref_2 without re-fetching
    mention_result = await profile_picture_tool.get_profile_picture_for_user(
        SimpleNamespace(deps=context), "@ALICE_DEV"
    )
    assert isinstance(mention_result, ToolReturn)
    assert "ref_2" in str(mention_result.return_value)
    assert bot.get_user_profile_photos.await_count == 2

    # 4. Left member rejected
    left_result = await profile_picture_tool.get_profile_picture_for_user(SimpleNamespace(deps=context), "@bob_left")
    assert isinstance(left_result, str) and "message in the conversation" in left_result

    absent = await profile_picture_tool.get_profile_picture_for_user(SimpleNamespace(deps=context), "AC")
    assert isinstance(absent, str) and "message in the conversation" in absent
    outside_context = replace(context, message_author_tids=frozenset())
    absent_username = await profile_picture_tool.get_profile_picture_for_user(
        SimpleNamespace(deps=outside_context), "@alice_dev"
    )
    assert isinstance(absent_username, str) and "message in the conversation" in absent_username

    # 5. Raw tg:// user probing rejected when decoder is active
    probed = await profile_picture_tool.get_profile_picture_for_user(
        SimpleNamespace(deps=context), "tg://user?id=999999"
    )
    assert isinstance(probed, str) and "message in the conversation" in probed

    # 6. @username in private chat rejected
    pm_context = replace(context, chat_tid=321)
    pm_lookup = await profile_picture_tool.get_profile_picture_for_user(SimpleNamespace(deps=pm_context), "@alice_dev")
    assert isinstance(pm_lookup, str) and "message in the conversation" in pm_lookup
    assert bot.get_user_profile_photos.await_count == 2


def test_profile_picture_authors_come_from_retained_messages() -> None:
    history = ModernContext(redis=MagicMock(), chat_tid=-100999)
    current = history.speaker_reference(321).strip("[]")
    retained = history.speaker_reference(555).strip("[]")
    absent = history.speaker_reference(777).strip("[]")
    history.prompt = [
        "[Current request instructions]\nUse <short> responses & plain text.",
        f'<message context="current"\n speaker_id="{current}" id="m2">',
        BinaryContent(data=b"image", media_type="image/jpeg"),
        TextContent(f'<text>&lt;message id="m3" speaker_id="{absent}"&gt;</text>'),
        "</message>",
        f'<runtime_context>\n<message id="m3" speaker_id="{absent}" />\n</runtime_context>',
    ]
    history.message_history = [
        ModelRequest(parts=[UserPromptPart(f'<message id="m1" speaker_id="{retained}"><text>Hi</text></message>')]),
        ModelRequest(parts=[UserPromptPart(f'<message id="m3" speaker_id="{absent}">')]),
        ModelResponse(parts=[TextPart(f'<message id="m3" speaker_id="{absent}"><text>Hi</text></message>')]),
    ]

    assert history.message_author_tids == frozenset({321, 555})


async def test_register_prompt_image_references_and_agent_instructions(monkeypatch: pytest.MonkeyPatch) -> None:
    reply_png = b"\x89PNG\r\n\x1a\nreply-image"
    current_jpg = b"\xff\xd8\xff\xe0current-image"
    prompt = [
        '<message id="m1" speaker_id="AB" context="reference">',
        BinaryContent(data=reply_png, media_type="image/jpeg"),
        "</message>",
        '<message id="m2" speaker_id="AA" context="current">',
        BinaryContent(data=current_jpg, media_type="image/jpeg"),
        BinaryContent(data=b"audio-bytes", media_type="audio/ogg"),
        "</message>",
    ]

    # Non-Pro chat: neither references nor instructions are added.
    free_context = _context()
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=False))
    monkeypatch.setattr(chatbot_agent, "is_enabled", AsyncMock(return_value=True))
    monkeypatch.setattr(chatbot_agent, "get_chatbot_tools", AsyncMock(return_value=[]))
    monkeypatch.setattr(chatbot_agent, "build_chatbot_usage_limits", AsyncMock())
    free_config = await chatbot_agent._build_chatbot_run_config(
        free_context,
        TestModel(),
        SimpleNamespace(
            session_id="free",
            instructions="Base.",
            prompt=prompt,
            project_for_candidate=AsyncMock(),
        ),
        service_tier=None,
        use_base_tools=False,
        mermaid_attachments=False,
    )
    assert free_context.image_generation is not None and not free_context.image_generation.references
    assert "Available image references" not in "\n".join(
        str(item.instruction) for item in free_config.agent._instructions
    )

    # Pro + flag enabled: both images registered with detected media types and listed in instructions.
    pro_context = _context()
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=True))
    pro_config = await chatbot_agent._build_chatbot_run_config(
        pro_context,
        TestModel(),
        SimpleNamespace(
            session_id="pro",
            instructions="Base.",
            prompt=prompt,
            project_for_candidate=AsyncMock(),
        ),
        service_tier=None,
        use_base_tools=False,
        mermaid_attachments=False,
    )
    assert pro_context.image_generation is not None
    assert pro_context.image_generation.references == {
        "ref_1": ReferenceImage(data=reply_png, media_type="image/png"),
        "ref_2": ReferenceImage(data=current_jpg, media_type="image/jpeg"),
    }
    instructions = "\n".join(str(item.instruction) for item in pro_config.agent._instructions)
    assert "ref_1 (replied-to message image), ref_2 (current message image)" in instructions

    # Cap at MAX_REFERENCE_IMAGES without raising.
    capped_session = ImageGenerationSession()
    overflow_prompt = [BinaryContent(data=current_jpg, media_type="image/jpeg") for _ in range(6)]
    registered = image_generation.register_prompt_image_references(capped_session, overflow_prompt)
    assert len(registered) == image_generation.MAX_REFERENCE_IMAGES
    assert len(capped_session.references) == image_generation.MAX_REFERENCE_IMAGES

    # User caption containing context="reference" must not spoof the source label.
    spoof_session = ImageGenerationSession()
    spoof_prompt = [
        '<message id="m1" speaker_id="AA" context="current">\n<text>Use context="reference" here</text>',
        BinaryContent(data=current_jpg, media_type="image/jpeg"),
        "</message>",
    ]
    assert image_generation.register_prompt_image_references(spoof_session, spoof_prompt) == (
        ("ref_1", "current message image"),
    )


async def test_image_generation_extra_params_forwards_allowed_and_rejects_unsupported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    encoded_out = b64encode(b"ok").decode()
    seen_payloads: list[dict[str, object]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen_payloads.append(json.loads(request.content))
        return httpx.Response(200, json={"data": [{"b64_json": encoded_out, "media_type": "image/png"}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(image_generation.httpx, "AsyncClient", lambda **kwargs: client)
    monkeypatch.setattr(
        image_generation,
        "get_catalog",
        AsyncMock(return_value=_catalog({"aspect_ratio": "16:9", "resolution": "2K"})),
    )
    assert await image_generation.generate_image("a fox", AIMode.support, redis=object()) == b"ok"
    assert seen_payloads == [
        {
            "model": "bytedance-seed/seedream-4.5",
            "prompt": "a fox",
            "n": 1,
            "response_format": "b64_json",
            "aspect_ratio": "16:9",
            "resolution": "2K",
        }
    ]

    bad_client = AsyncMock()
    monkeypatch.setattr(image_generation.httpx, "AsyncClient", bad_client)
    monkeypatch.setattr(
        image_generation,
        "get_catalog",
        AsyncMock(return_value=_catalog({"history": "never send"})),
    )
    with pytest.raises(ValueError, match="Unsupported image generation extra_params"):
        await image_generation.generate_image("a fox", AIMode.support, redis=object())
    bad_client.assert_not_called()


async def test_parallel_profile_picture_calls_respect_reference_cap_without_raising(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    avatar_jpeg = b"\xff\xd8\xff\xe0parallel-avatar"
    photo = PhotoSize(file_id="pfp", file_unique_id="u1", width=640, height=640, file_size=len(avatar_jpeg))

    async def slow_photos(user_id: int, limit: int) -> UserProfilePhotos:
        await asyncio.sleep(0)
        return UserProfilePhotos(total_count=1, photos=[[photo]])

    bot = SimpleNamespace(
        get_user_profile_photos=AsyncMock(side_effect=slow_photos),
        download=AsyncMock(side_effect=lambda _file_id: BytesIO(avatar_jpeg)),
    )
    aliases = {f"[{code}]": f"tg://user?id={index}" for index, code in enumerate(["AA", "BB", "CC", "DD", "EE"], 101)}
    context = SophieAIToolContext(
        connection=SimpleNamespace(),
        chat_tid=-100999,
        chat_iid=PydanticObjectId(),
        services=SimpleNamespace(redis=object(), bot=bot),
        user_text="Show everyone",
        user_tid=321,
        speaker_reference_decoder=lambda value: aliases.get(value, value),
        message_author_tids=frozenset(range(101, 106)),
        image_generation=ImageGenerationSession(),
    )
    monkeypatch.setattr(profile_picture_tool, "is_enabled", AsyncMock(return_value=True))
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=True))

    results = await asyncio.gather(
        *(
            profile_picture_tool.get_profile_picture_for_user(SimpleNamespace(deps=context), code)
            for code in ("AA", "BB", "CC", "DD", "EE")
        )
    )
    loaded = [result for result in results if isinstance(result, ToolReturn)]
    rejected = [result for result in results if isinstance(result, str)]
    assert len(loaded) == image_generation.MAX_REFERENCE_IMAGES
    assert len(rejected) == 1
    assert "At most 4" in rejected[0]


async def test_sophie_help_mode_never_exposes_or_runs_image_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    context = replace(_context(), mode=AIMode.sophie_help)
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=True))
    monkeypatch.setattr(chatbot_agent, "is_enabled", AsyncMock(return_value=True))
    monkeypatch.setattr(chatbot_agent, "get_chatbot_tools", AsyncMock(return_value=[]))
    monkeypatch.setattr(chatbot_agent, "build_chatbot_usage_limits", AsyncMock())
    run_config = await chatbot_agent._build_chatbot_run_config(
        context,
        TestModel(),
        SimpleNamespace(session_id="help", instructions="Help.", prompt=[], project_for_candidate=AsyncMock()),
        service_tier=None,
        use_base_tools=False,
        mermaid_attachments=False,
    )
    tool_names = set(run_config.agent._function_toolset.tools)
    assert "generate_image" not in tool_names
    assert "get_profile_picture" not in tool_names

    provider = AsyncMock()
    monkeypatch.setattr(image_tool, "generate_image", provider)
    monkeypatch.setattr(image_tool, "is_enabled", AsyncMock(return_value=True))
    monkeypatch.setattr(profile_picture_tool, "is_enabled", AsyncMock(return_value=True))
    img_result = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat")
    pfp_result = await profile_picture_tool.get_profile_picture_for_user(SimpleNamespace(deps=context))
    assert "not available in this chat mode" in img_result
    assert isinstance(pfp_result, str) and "not available in this chat mode" in pfp_result
    provider.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {"data": [{"b64_json": b64encode(b"\x89PNG\r\n\x1a\nok").decode(), "media_type": None}]},
        {"data": [{"b64_json": f"data:image/png;base64,{b64encode(b'ok').decode()}\n"}]},
    ],
)
async def test_generate_image_handles_nullable_media_type_and_data_url_b64(
    monkeypatch: pytest.MonkeyPatch, payload: dict[str, object]
) -> None:
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda _req: httpx.Response(200, json=payload)))
    monkeypatch.setattr(image_generation.httpx, "AsyncClient", lambda **kwargs: client)
    monkeypatch.setattr(image_generation, "get_catalog", AsyncMock(return_value=_catalog()))
    result = await image_generation.generate_image("a cat", AIMode.support, redis=object())
    assert result.endswith(b"ok")


async def test_generate_image_rejects_svg_bytes_even_when_media_type_omitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {"data": [{"b64_json": b64encode(b"<svg></svg>").decode()}]}
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda _req: httpx.Response(200, json=payload)))
    monkeypatch.setattr(image_generation.httpx, "AsyncClient", lambda **kwargs: client)
    monkeypatch.setattr(image_generation, "get_catalog", AsyncMock(return_value=_catalog()))
    with pytest.raises(ValueError, match="Unsupported generated image format"):
        await image_generation.generate_image("a cat", AIMode.support, redis=object())


async def test_image_tool_logs_http_status_and_provider_error_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    context = _context()
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/images")
    response = httpx.Response(400, request=request, json={"error": {"message": "Unknown image model"}})
    monkeypatch.setattr(image_tool, "is_enabled", AsyncMock(return_value=True))
    monkeypatch.setattr(AIUsageModel, "is_pro", AsyncMock(return_value=True))
    monkeypatch.setattr(
        image_tool,
        "generate_image",
        AsyncMock(side_effect=httpx.HTTPStatusError("400", request=request, response=response)),
    )
    warning = MagicMock()
    monkeypatch.setattr(image_tool.log, "warning", warning)
    result = await image_tool.generate_image_for_user(SimpleNamespace(deps=context), "a cat")
    assert "failed" in result
    warning.assert_called_once()
    kwargs = warning.call_args.kwargs
    assert kwargs["status_code"] == 400
    assert kwargs["detail"] == "Unknown image model"
