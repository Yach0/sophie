from __future__ import annotations

from collections.abc import AsyncIterator
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi import HTTPException
from httpx2 import HTTPError
from pydantic import BaseModel, ValidationError
from pydantic_ai.models.test import TestModel

from sophie_bot.db.models.ai.ai_catalog import (
    AICatalogModelModel,
    AICatalogProviderModel,
    AIModelPurpose,
    AIModelRole,
)
from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.db.models.chat import ChatModel
from src.telegram.modules.ai.api import catalog
from src.telegram.modules.ai.api.catalog_schemas import (
    ModelCreate,
    ModelExport,
    ModelUpdate,
    ProviderCreate,
    ProviderUpdate,
)
from src.telegram.modules.ai.utils.models.ai_catalog import load_catalog, resolve_role, resolve_roles
from src.telegram.modules.ai.utils.models.ai_model_factory import build_purpose_plan, role_candidate

ACTOR = Mock(spec=ChatModel, tid=123)

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("db_init")]


@pytest.fixture(autouse=True)
async def _no_version_bump() -> AsyncIterator[AsyncMock]:
    # bump_version writes to Redis, which the DB fixture does not provide; the routes are covered
    # for it by asserting the mock is awaited where it matters.
    with patch.object(catalog, "bump_version", AsyncMock()) as bump:
        try:
            yield bump
        finally:
            await _clear()


async def _clear() -> None:
    await AICatalogProviderModel.delete_all()
    await AICatalogModelModel.delete_all()


async def test_create_provider_refuses_a_duplicate_name(_no_version_bump, test_services: object) -> None:
    await _clear()
    await catalog.create_provider(
        ProviderCreate(name="openrouter", kind="openrouter", api_key="sk-1234abcd"), services=test_services, actor=ACTOR
    )

    with pytest.raises(HTTPException) as error:
        await catalog.create_provider(ProviderCreate(name="openrouter", kind="openrouter"), services=test_services, actor=ACTOR)

    assert error.value.status_code == 409


async def test_provider_list_masks_the_key_and_never_returns_it(_no_version_bump, test_services: object) -> None:
    await _clear()
    await catalog.create_provider(
        ProviderCreate(name="openrouter", kind="openrouter", api_key="sk-abcdef1234"), services=test_services, actor=ACTOR
    )

    result = await catalog.list_providers()

    assert result[0].has_key
    assert result[0].api_key_masked == "sk-…1234"
    # The plaintext key is not a field of the response model at all.
    assert "api_key" not in result[0].model_dump()


async def test_updating_a_provider_without_a_key_keeps_the_stored_one(_no_version_bump, test_services: object) -> None:
    await _clear()
    await catalog.create_provider(
        ProviderCreate(name="openrouter", kind="openrouter", api_key="sk-original"), services=test_services, actor=ACTOR
    )

    await catalog.update_provider("openrouter", ProviderUpdate(enabled=False), services=test_services, actor=ACTOR)

    stored = await AICatalogProviderModel.find_one(AICatalogProviderModel.name == "openrouter")
    assert stored.api_key == "sk-original"
    assert stored.enabled is False
    # Every mutation must invalidate the running catalog, or the change never reaches Sophie.
    assert _no_version_bump.await_count >= 1


async def test_updating_a_provider_with_an_empty_key_clears_it(_no_version_bump, test_services: object) -> None:
    await _clear()
    await catalog.create_provider(
        ProviderCreate(name="openrouter", kind="openrouter", api_key="sk-original"), services=test_services, actor=ACTOR
    )

    await catalog.update_provider("openrouter", ProviderUpdate(api_key=""), services=test_services, actor=ACTOR)

    stored = await AICatalogProviderModel.find_one(AICatalogProviderModel.name == "openrouter")
    assert stored.api_key == ""


async def test_creating_a_model_carries_its_roles(_no_version_bump, test_services: object) -> None:
    await _clear()
    role = AIModelRole(mode="support", purpose=AIModelPurpose.summary)

    result = await catalog.create_model(
        ModelCreate(name="openai/gpt-5.5", provider="openrouter", roles=[role]), services=test_services, actor=ACTOR
    )

    assert result.roles == [role]
    stored = await AICatalogModelModel.find_one(AICatalogModelModel.name == "openai/gpt-5.5")
    assert stored.provider == "openrouter"


async def test_model_capacity_round_trips_and_can_be_updated_or_cleared(
    _no_version_bump: object, test_services: object
) -> None:
    await _clear()
    created = await catalog.create_model(
        ModelCreate(name="custom/model", provider="custom", context_window_tokens=32768),
        services=test_services,
        actor=ACTOR,
    )
    assert created.context_window_tokens == 32768
    assert (await catalog.list_models())[0].context_window_tokens == 32768

    unchanged = await catalog.update_model(
        "custom/model", ModelUpdate(supports_images=False), services=test_services, actor=ACTOR
    )
    assert unchanged.context_window_tokens == 32768
    updated = await catalog.update_model(
        "custom/model", ModelUpdate(context_window_tokens=65536), services=test_services, actor=ACTOR
    )
    assert updated.context_window_tokens == 65536
    stored = await AICatalogModelModel.find_one(AICatalogModelModel.name == "custom/model")
    assert stored.context_window_tokens == 65536
    cleared = await catalog.update_model(
        "custom/model", ModelUpdate(context_window_tokens=None), services=test_services, actor=ACTOR
    )
    assert cleared.context_window_tokens is None
    assert (await catalog.list_models())[0].context_window_tokens is None


@pytest.mark.parametrize("model_type", [AICatalogModelModel, ModelCreate, ModelUpdate, ModelExport])
@pytest.mark.parametrize("capacity", [0, -1, True, 1.5, "32768"])
async def test_model_capacity_must_be_a_positive_integer(model_type: type[BaseModel], capacity: object) -> None:
    with pytest.raises(ValidationError, match="context_window_tokens"):
        model_type(name="configured/model", provider="custom", context_window_tokens=capacity)


async def test_existing_model_rows_without_capacity_remain_nullable(
    _no_version_bump: object, test_services: object
) -> None:
    await _clear()
    await catalog.create_provider(ProviderCreate(name="openrouter", kind="openrouter"), services=test_services, actor=ACTOR)
    await catalog.create_model(
        ModelCreate(
            name="existing/model",
            provider="openrouter",
            roles=[AIModelRole(mode="support", purpose=AIModelPurpose.chatbot)],
        ),
        services=test_services,
        actor=ACTOR,
    )
    await AICatalogModelModel.get_pymongo_collection().update_one(
        {"name": "existing/model"}, {"$unset": {"context_window_tokens": ""}}
    )
    snapshot = await load_catalog(redis=test_services.redis)
    assert snapshot.models["existing/model"].context_window_tokens is None
    assert snapshot.roles_for(AIMode.support, AIModelPurpose.chatbot)[0].context_window_tokens is None
    assert (await catalog.list_models())[0].context_window_tokens is None


async def test_catalog_size_reaches_roles_candidates_and_flag_override(
    _no_version_bump: object, test_services: object
) -> None:
    await _clear()
    await catalog.create_provider(ProviderCreate(name="openrouter", kind="openrouter"), services=test_services, actor=ACTOR)
    await catalog.create_model(
        ModelCreate(
            name="primary/model",
            provider="openrouter",
            context_window_tokens=32768,
            roles=[AIModelRole(mode="support", purpose=AIModelPurpose.chatbot)],
        ),
        services=test_services,
        actor=ACTOR,
    )
    await catalog.create_model(
        ModelCreate(name="override/model", provider="openrouter", context_window_tokens=8192),
        services=test_services,
        actor=ACTOR,
    )
    snapshot = await load_catalog(redis=test_services.redis)
    role = snapshot.roles_for("support", AIModelPurpose.chatbot)[0]
    assert snapshot.models["primary/model"].context_window_tokens == role.context_window_tokens == 32768
    with patch(
        "src.telegram.modules.ai.utils.models.ai_model_factory.get_ai_model",
        side_effect=lambda name, **_kwargs: TestModel(model_name=name),
    ):
        assert role_candidate(role).context_window_tokens == 32768
        plan = await build_purpose_plan(
            AIMode.support, AIModelPurpose.chatbot, override_name="override/model", redis=test_services.redis
        )
    assert [(candidate.model_name, candidate.context_window_tokens) for candidate in plan.candidates] == [
        ("override/model", 8192),
        ("primary/model", 32768),
    ]
    assert plan.context_window_tokens == 8192
    with patch.object(catalog, "get_catalog", catalog.load_catalog):
        resolution = await catalog.get_resolution(services=test_services)
    assert resolution.per_mode["support"]["chatbot"].candidates[0].context_window_tokens == 32768


@pytest.mark.parametrize("assigned_capacity", [32768, 65536, None])
async def test_explicit_capacity_assignment_clears_migration_provenance(
    _no_version_bump: object, test_services: object, assigned_capacity: int | None
) -> None:
    await _clear()
    await catalog.create_model(
        ModelCreate(name="migrated/model", provider="openrouter", context_window_tokens=32768),
        services=test_services,
        actor=ACTOR,
    )
    marker = "_migration_add_ai_model_context_sizes"
    collection = AICatalogModelModel.get_pymongo_collection()
    await collection.update_one(
        {"name": "migrated/model"},
        {"$set": {marker: {"context_window_tokens": 32768, "openrouter_id": "migrated/model", "was_null": False}}},
    )
    await catalog.update_model(
        "migrated/model", ModelUpdate(supports_images=False), services=test_services, actor=ACTOR
    )
    assert marker in await collection.find_one({"name": "migrated/model"})
    await catalog.update_model(
        "migrated/model", ModelUpdate(context_window_tokens=assigned_capacity), services=test_services, actor=ACTOR
    )
    stored = await collection.find_one({"name": "migrated/model"})
    assert stored["context_window_tokens"] == assigned_capacity
    assert marker not in stored


async def test_deleting_a_model_removes_it(_no_version_bump, test_services: object) -> None:
    await _clear()
    await catalog.create_model(ModelCreate(name="openai/gpt-5.5", provider="openrouter"), services=test_services, actor=ACTOR)

    await catalog.delete_model("openai/gpt-5.5", services=test_services, actor=ACTOR)

    assert await AICatalogModelModel.find_one(AICatalogModelModel.name == "openai/gpt-5.5") is None


async def test_updating_a_missing_model_is_a_404(_no_version_bump, test_services: object) -> None:
    await _clear()
    with pytest.raises(HTTPException) as error:
        await catalog.update_model("nope", ModelUpdate(enabled=False), services=test_services, actor=ACTOR)

    assert error.value.status_code == 404


async def test_meta_exposes_the_enums_the_panel_builds_pickers_from() -> None:
    meta = await catalog.get_meta()

    assert "openrouter" in meta.provider_kinds
    assert "sophie_inspect" in meta.purposes
    assert "image_generation" in meta.purposes
    # The two private-chat modes carry their own roles now, so they are offered too.
    assert "sophie_pm" in meta.modes
    assert "support" in meta.modes
    assert meta.model_override_flags["chatbot"] == "ai_chatbot_model"
    assert meta.model_override_flags["moderation_reason"] == "ai_moderation_reason_model"
    assert "memory_writer" in meta.purposes
    assert set(meta.model_override_flags) == set(meta.purposes) - {"memory_writer", "transcription", "moderation", "image_generation"}


async def test_openrouter_proxy_trims_the_upstream_shape(test_services: object) -> None:
    payload = {
        "data": [
            {
                "id": "openai/gpt-5.5",
                "name": "GPT-5.5",
                "description": "d",
                "context_length": 400000,
                "pricing": {"prompt": "0.0000015", "completion": "0.000006"},
                "architecture": {"input_modalities": ["text", "image"]},
            },
            # An entry with no id cannot be stored by name, so it is dropped.
            {"name": "no id"},
        ]
    }
    response = SimpleNamespace(json=lambda: payload, raise_for_status=lambda: None)
    with patch.object(catalog.ai_http_client, "get", AsyncMock(return_value=response)):
        models = await catalog.list_openrouter_models(test_services)

    assert len(models) == 1
    model = models[0]
    assert model.id == "openai/gpt-5.5"
    assert model.prompt_price == 1.5
    assert model.completion_price == 6.0
    assert model.modalities == ["text", "image"]


async def test_openrouter_proxy_merges_dedicated_image_models_and_deduplicates(test_services: object) -> None:
    chat_payload = {
        "data": [
            {
                "id": "google/gemini-2.5-flash-image",
                "name": "Gemini 2.5 Flash Image",
                "context_length": 32768,
                "pricing": {"prompt": "0.0000003", "completion": "0.00003"},
                "architecture": {"input_modalities": ["text", "image"]},
            },
        ]
    }
    image_payload = {
        "data": [
            {
                "id": "google/gemini-2.5-flash-image",
                "name": "Duplicate without pricing",
                "architecture": {"input_modalities": ["text", "image"]},
            },
            {
                "id": "bytedance-seed/seedream-4.5",
                "name": "Seedream 4.5",
                "architecture": {"input_modalities": ["text", "image"]},
            },
        ]
    }

    async def fake_get(url: str, *, headers: dict[str, str]) -> SimpleNamespace:
        payload = image_payload if url.endswith("/images/models") else chat_payload
        return SimpleNamespace(json=lambda: payload, raise_for_status=lambda: None)

    with patch.object(catalog.ai_http_client, "get", AsyncMock(side_effect=fake_get)):
        models = await catalog.list_openrouter_models(test_services)

    assert [model.id for model in models] == ["google/gemini-2.5-flash-image", "bytedance-seed/seedream-4.5"]
    assert models[0].prompt_price == 0.3
    assert models[1].name == "Seedream 4.5"


async def test_openrouter_proxy_returns_bad_gateway(test_services: object) -> None:
    with (
        patch.object(catalog.ai_http_client, "get", AsyncMock(side_effect=HTTPError("boom"))),
        pytest.raises(HTTPException) as error,
    ):
        await catalog.list_openrouter_models(test_services)
    assert error.value.status_code == 502


async def test_openrouter_model_picker_uses_the_current_catalog_key(
    _no_version_bump: object, test_services: object
) -> None:
    await _clear()
    await catalog.create_provider(
        ProviderCreate(name="openrouter", kind="openrouter", api_key="catalog-key"), services=test_services, actor=ACTOR
    )
    await load_catalog(redis=test_services.redis)
    response = SimpleNamespace(json=lambda: {"data": []}, raise_for_status=lambda: None)
    with patch.object(catalog.ai_http_client, "get", AsyncMock(return_value=response)) as fetch:
        await catalog.list_openrouter_models(test_services)
    assert fetch.await_args.kwargs["headers"]["Authorization"] == "Bearer catalog-key"

    await catalog.update_provider("openrouter", ProviderUpdate(api_key=""), services=test_services, actor=ACTOR)
    await load_catalog(redis=test_services.redis)
    with patch.object(catalog.ai_http_client, "get", AsyncMock(return_value=response)) as fetch:
        await catalog.list_openrouter_models(test_services)
    assert "Authorization" not in fetch.await_args.kwargs["headers"]


async def test_resolution_is_strict_and_scoped_to_each_modes_purposes(_no_version_bump, test_services: object) -> None:
    """The table shows exactly what Sophie resolves: a mode's own role, or nothing, and only the
    purposes that mode can actually use."""
    await _clear()
    await catalog.create_provider(ProviderCreate(name="openrouter", kind="openrouter"), services=test_services, actor=ACTOR)
    await catalog.create_model(
        ModelCreate(
            name="ent/chat",
            provider="openrouter",
            roles=[AIModelRole(mode="entertainment", purpose=AIModelPurpose.chatbot)],
        ),
        services=test_services,
        actor=ACTOR,
    )
    await catalog.create_model(
        ModelCreate(
            name="support/summary",
            provider="openrouter",
            roles=[AIModelRole(mode="support", purpose=AIModelPurpose.summary)],
        ),
        services=test_services,
        actor=ACTOR,
    )
    # A fresh snapshot must be loaded so the just-created roles are visible.
    with patch.object(catalog, "get_catalog", catalog.load_catalog):
        resolution = await catalog.get_resolution(services=test_services)

    assert "disabled" not in resolution.modes
    assert {"sophie_pm", "sophie_help"} <= set(resolution.modes)
    ent = resolution.per_mode["entertainment"]
    assert ent["chatbot"].model == "ent/chat"
    # No entertainment filters model and no fallback → the cell is present but empty.
    assert ent["filters"].model is None
    # AI reasons are available in every enabled group mode, though no model was configured here.
    assert ent["moderation_reason"].model is None
    assert "sophie_inspect" not in ent
    assert resolution.per_mode["support"]["summary"].model == "support/summary"
    # Only the help mode may inspect Sophie's source.
    assert "sophie_inspect" in resolution.per_mode["sophie_help"]
    assert "summary" not in resolution.per_mode["sophie_pm"]


async def test_export_round_trips_through_import(_no_version_bump, test_services: object) -> None:
    await _clear()
    await catalog.create_model(
        ModelCreate(
            name="a/model",
            provider="openrouter",
            context_window_tokens=49152,
            roles=[AIModelRole(mode="support", purpose=AIModelPurpose.chatbot)],
        ),
        services=test_services,
        actor=ACTOR,
    )

    exported = await catalog.export_catalog()
    assert [model.name for model in exported.models] == ["a/model"]
    assert exported.models[0].context_window_tokens == 49152

    await _clear()
    result = await catalog.import_catalog(exported, services=test_services, actor=ACTOR)

    assert result.models_created == 1
    stored = await AICatalogModelModel.find_one(AICatalogModelModel.name == "a/model")
    assert stored.roles[0].purpose == AIModelPurpose.chatbot
    assert stored.context_window_tokens == 49152


async def test_merge_import_leaves_models_absent_from_the_file_alone(_no_version_bump, test_services: object) -> None:
    await _clear()
    await catalog.create_model(ModelCreate(name="kept/model", provider="openrouter"), services=test_services, actor=ACTOR)

    incoming = catalog.CatalogExport(models=[catalog.ModelExport(name="new/model", provider="openrouter")])
    result = await catalog.import_catalog(incoming, services=test_services, actor=ACTOR)

    assert result.models_created == 1 and result.deleted == 0
    names = {model.name async for model in AICatalogModelModel.find_all()}
    assert names == {"kept/model", "new/model"}


async def test_replace_import_removes_models_absent_from_the_file(_no_version_bump, test_services: object) -> None:
    await _clear()
    await catalog.create_model(ModelCreate(name="stale/model", provider="openrouter"), services=test_services, actor=ACTOR)
    await catalog.create_model(ModelCreate(name="kept/model", provider="openrouter"), services=test_services, actor=ACTOR)

    incoming = catalog.CatalogExport(models=[catalog.ModelExport(name="kept/model", provider="openrouter")])
    result = await catalog.import_catalog(incoming, replace=True, services=test_services, actor=ACTOR)

    assert result.deleted == 1
    names = {model.name async for model in AICatalogModelModel.find_all()}
    assert names == {"kept/model"}


async def test_meta_scopes_purposes_to_each_mode(_no_version_bump, test_services: object) -> None:
    """meta.mode_purposes is what the panel greys the role picker and resolution table against."""
    meta = await catalog.get_meta()

    assert set(meta.modes) == set(meta.mode_purposes)
    assert "summary" not in meta.mode_purposes["sophie_pm"]
    assert "filters" not in meta.mode_purposes["sophie_pm"]
    assert meta.mode_purposes["sophie_help"] == ["chatbot", "sophie_inspect"]
    assert "sophie_inspect" not in meta.mode_purposes["support"]


async def test_provider_models_queries_an_openai_compatible_endpoint(_no_version_bump, test_services: object) -> None:
    """A custom provider's models come from its own /models, with its own key."""
    await _clear()
    await catalog.create_provider(
        ProviderCreate(
            name="qwencloud",
            kind="openai_compatible",
            base_url="https://example.com/v1",
            api_key="sk-custom",
        ),
        services=test_services,
        actor=ACTOR,
    )
    payload = {"data": [{"id": "qwen3-vl-flash"}, {"id": "qwen-max"}]}
    response = SimpleNamespace(json=lambda: payload, raise_for_status=lambda: None)
    with patch.object(catalog.ai_http_client, "get", AsyncMock(return_value=response)) as get:
        models = await catalog.list_provider_models("qwencloud")

    assert [model.id for model in models] == ["qwen3-vl-flash", "qwen-max"]
    called_url = get.await_args.args[0]
    assert called_url == "https://example.com/v1/models"
    assert get.await_args.kwargs["headers"]["Authorization"] == "Bearer sk-custom"


async def test_provider_models_404s_for_an_unknown_provider(_no_version_bump, test_services: object) -> None:
    await _clear()
    with pytest.raises(HTTPException) as error:
        await catalog.list_provider_models("nope")
    assert error.value.status_code == 404


async def test_a_role_carries_its_own_service_tier_and_reasoning(_no_version_bump, test_services: object) -> None:
    """The same model can be flex for one role and normal for another."""

    await _clear()
    await catalog.create_provider(ProviderCreate(name="openrouter", kind="openrouter"), services=test_services, actor=ACTOR)
    await catalog.create_model(
        ModelCreate(
            name="one/model",
            provider="openrouter",
            roles=[
                AIModelRole(
                    mode="support", purpose=AIModelPurpose.research, service_tier="flex", reasoning_effort="high"
                ),
                AIModelRole(
                    mode="support", purpose=AIModelPurpose.chatbot, service_tier="none", reasoning_effort="low"
                ),
            ],
        ),
        services=test_services,
        actor=ACTOR,
    )
    await load_catalog(redis=test_services.redis)

    research = await resolve_role("support", AIModelPurpose.research, redis=test_services.redis)
    chatbot = await resolve_role("support", AIModelPurpose.chatbot, redis=test_services.redis)

    assert research.model_name == chatbot.model_name == "one/model"
    assert research.service_tier == "flex" and research.reasoning_effort == "high"
    assert chatbot.service_tier == "none" and chatbot.reasoning_effort == "low"


async def _create_chain(*models: tuple[str, int, bool], test_services: object) -> None:
    """Several models claiming the same (support, chatbot), each with its own priority."""
    await _clear()
    await catalog.create_provider(ProviderCreate(name="openrouter", kind="openrouter"), services=test_services, actor=ACTOR)
    for name, priority, supports_images in models:
        await catalog.create_model(
            ModelCreate(
                name=name,
                provider="openrouter",
                supports_images=supports_images,
                roles=[AIModelRole(mode="support", purpose=AIModelPurpose.chatbot, priority=priority)],
            ),
            services=test_services,
            actor=ACTOR,
        )


async def test_a_shared_purpose_resolves_to_a_chain_ordered_by_priority_then_name(
    _no_version_bump, test_services: object
) -> None:
    """Lower priority runs first; equal priorities fall back to the name so Mongo's order never leaks."""
    await _create_chain(("b/model", 0, True), ("a/model", 0, True), ("z/model", -1, True), test_services=test_services)
    await load_catalog(redis=test_services.redis)

    roles = await resolve_roles("support", AIModelPurpose.chatbot, redis=test_services.redis)

    assert [role.model_name for role in roles] == ["z/model", "a/model", "b/model"]


async def test_a_model_claiming_one_purpose_twice_is_tried_once(_no_version_bump, test_services: object) -> None:
    """A duplicate role row never meant "run this model twice in a row"."""
    await _clear()
    await catalog.create_provider(ProviderCreate(name="openrouter", kind="openrouter"), services=test_services, actor=ACTOR)
    await catalog.create_model(
        ModelCreate(
            name="one/model",
            provider="openrouter",
            roles=[
                AIModelRole(mode="support", purpose=AIModelPurpose.chatbot),
                AIModelRole(mode="support", purpose=AIModelPurpose.chatbot, priority=5),
            ],
        ),
        services=test_services,
        actor=ACTOR,
    )
    await load_catalog(redis=test_services.redis)

    roles = await resolve_roles("support", AIModelPurpose.chatbot, redis=test_services.redis)

    assert [role.model_name for role in roles] == ["one/model"]


async def test_resolution_exposes_the_whole_chain_and_its_image_support(
    _no_version_bump, test_services: object
) -> None:
    """The panel sees every candidate in run order, so an operator can tell what failover will do."""
    await _create_chain(("first/model", 0, True), ("second/model", 1, False), test_services=test_services)

    with patch.object(catalog, "get_catalog", catalog.load_catalog):
        resolution = await catalog.get_resolution(services=test_services)

    chatbot = resolution.per_mode["support"]["chatbot"]
    # ``model`` stays the one that runs first, so a panel reading only that field keeps working.
    assert chatbot.model == "first/model"
    assert [(candidate.model, candidate.priority, candidate.supports_images) for candidate in chatbot.candidates] == [
        ("first/model", 0, True),
        ("second/model", 1, False),
    ]


async def test_meta_exposes_service_tiers_and_reasoning_efforts() -> None:
    meta = await catalog.get_meta()
    assert "flex" in meta.service_tiers
    assert meta.reasoning_efforts == ["low", "medium", "high"]


async def test_imported_capacity_is_operator_owned_not_migration_owned(
    _no_version_bump: object, test_services: object
) -> None:
    await _clear()
    await catalog.create_model(
        ModelCreate(name="migrated/model", provider="openrouter", context_window_tokens=32768),
        services=test_services,
        actor=ACTOR,
    )
    marker = "_migration_add_ai_model_context_sizes"
    collection = AICatalogModelModel.get_pymongo_collection()
    await collection.update_one(
        {"name": "migrated/model"},
        {"$set": {marker: {"context_window_tokens": 32768, "openrouter_id": "migrated/model", "was_null": False}}},
    )
    imported = await catalog.import_catalog(
        catalog.CatalogExport(
            models=[ModelExport(name="migrated/model", provider="openrouter", context_window_tokens=32768)]
        ),
        services=test_services,
        actor=ACTOR,
    )
    assert imported.models_updated == 1
    stored = await collection.find_one({"name": "migrated/model"})
    assert stored["context_window_tokens"] == 32768
    assert marker not in stored
