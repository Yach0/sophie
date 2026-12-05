from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from httpx2 import ASGITransport, AsyncClient

from sophie_bot.config import CONFIG
from sophie_bot.db.cache.locale import LocaleStore
from sophie_bot.db.models.ai.ai_catalog import (
    AICatalogModelModel,
    AICatalogProviderModel,
)
from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.services.i18n import i18n
from sophie_bot.services.rest import create_app
from sophie_bot.utils.api import auth as auth_utils
from sophie_bot.utils.cached import RedisCache
from src.telegram.modules.ai.api import api_router as ai_api_router
from src.telegram.modules.ai.api import catalog
from src.telegram.modules.rest.api import auth, auth_router, feature_flags_router
from src.telegram.modules.rest.api import feature_flags as flags_api

pytestmark = pytest.mark.asyncio


def _app(redis: object):
    app = create_app()
    app.state.services = SimpleNamespace(
        redis=redis,
        locales=LocaleStore(
            RedisCache(redis),
            i18n,
            CONFIG.default_locale,
        ),
    )
    for router in (auth_router, feature_flags_router, ai_api_router):
        app.include_router(router, prefix="/v1")
    return app

_OWNER_TID = -99001
_OPERATOR_TOKEN = "panel-integration-token"


async def _seed_owner() -> None:
    if await ChatModel.get_by_tid(_OWNER_TID):
        return
    await ChatModel(
        tid=_OWNER_TID,
        type=ChatType.private,
        first_name_or_title="Owner",
        username=None,
        is_bot=False,
        last_saw=datetime.now(UTC),
    ).insert()


async def _operator_client(
    monkeypatch: pytest.MonkeyPatch,
    redis: object,
) -> AsyncClient:
    """A client authenticated exactly the way the panel authenticates: static token → operator JWT."""
    monkeypatch.setattr(auth.CONFIG, "api_operator_token", _OPERATOR_TOKEN)
    monkeypatch.setattr(auth.CONFIG, "owner_id", _OWNER_TID)
    monkeypatch.setattr(auth_utils.CONFIG, "api_jwt_secret", "a" * 40)
    await _seed_owner()

    client = AsyncClient(
        transport=ASGITransport(app=_app(redis)),
        base_url="http://panel.test",
    )
    login = await client.post("/v1/auth/login/operator", json={"token": _OPERATOR_TOKEN})
    assert login.status_code == 200, login.text
    client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
    return client


@pytest.mark.usefixtures("db_init")
async def test_operator_role_overrides_are_independent(monkeypatch: pytest.MonkeyPatch, test_redis: object) -> None:
    feature = "ai_chatbot_show_model_name"
    prefix = "/v1/operator/feature-flags"
    beta_url = f"{prefix}/{feature}/role/beta"
    stable_url = f"{prefix}/{feature}/role/stable"
    beta_override = {"role": "beta", "feature": feature, "value": True}
    stable_override = {"role": "stable", "feature": feature, "value": False}

    client = await _operator_client(monkeypatch, test_redis)
    try:
        assert (await client.get(beta_url)).status_code == 404
        created = await client.put(beta_url, json={"value": True})
        assert created.status_code == 200 and created.json() == beta_override
        assert (await client.get(stable_url)).status_code == 404
        assert (await client.put(stable_url, json={"value": False})).json() == stable_override

        listed = await client.get(f"{prefix}/role-overrides")
        assert listed.status_code == 200
        assert listed.json() == [beta_override, stable_override]
        filtered = await client.get(f"{prefix}/role-overrides", params={"role": "stable"})
        assert filtered.status_code == 200 and filtered.json() == [stable_override]

        read = await client.get(beta_url)
        assert read.status_code == 200 and read.json() == beta_override
        global_flags = await client.get(prefix)
        global_flag = next(flag for flag in global_flags.json() if flag["name"] == feature)
        assert global_flag["value"] is False and global_flag["overridden"] is False

        deleted = await client.delete(beta_url)
        assert deleted.status_code == 204 and not deleted.content
        assert (await client.get(beta_url)).status_code == 404
        assert (await client.get(stable_url)).json() == stable_override
        assert (await client.delete(stable_url)).status_code == 204
    finally:
        await client.aclose()


@pytest.mark.usefixtures("db_init")
async def test_role_override_rejects_invalid_requests(monkeypatch: pytest.MonkeyPatch, test_redis: object) -> None:
    prefix = "/v1/operator/feature-flags"
    beta_url = f"{prefix}/ai_chatbot_show_model_name/role/beta"
    async with AsyncClient(transport=ASGITransport(app=_app(test_redis)), base_url="http://panel.test") as client:
        assert (await client.put(beta_url, json={"value": True})).status_code == 401

    client = await _operator_client(monkeypatch, test_redis)
    try:
        assert (await client.put(beta_url, json={"value": "yes"})).status_code == 422
        assert (await client.put(f"{prefix}/unknown/role/beta", json={"value": True})).status_code == 404
        assert (
            await client.put(f"{prefix}/ai_chatbot_show_model_name/role/unknown", json={"value": True})
        ).status_code == 422
        assert (await client.get(f"{prefix}/role-overrides", params={"role": "unknown"})).status_code == 422
        assert (await client.get(beta_url)).status_code == 404
    finally:
        await client.aclose()


@pytest.mark.usefixtures("db_init")
async def test_the_panel_flow_works_through_the_real_app(
    monkeypatch: pytest.MonkeyPatch,
    test_redis: object,
) -> None:

    # The db fixture is session-scoped, so start from a clean catalog regardless of test order.
    await AICatalogProviderModel.delete_all()
    await AICatalogModelModel.delete_all()
    audit = Mock()
    monkeypatch.setattr(catalog, "security_log", audit)

    client = await _operator_client(monkeypatch, test_redis)
    try:
        # The panel loads meta to build its pickers.
        meta = await client.get("/v1/operator/ai/catalog/meta")
        assert meta.status_code == 200
        assert "openrouter" in meta.json()["provider_kinds"]

        # Create a provider, then a model tagged with a role, then read them back.
        created = await client.post(
            "/v1/operator/ai/catalog/providers",
            json={"name": "openrouter", "kind": "openrouter", "api_key": "sk-integration-1234", "enabled": True},
        )
        assert created.status_code == 201, created.text
        # The wire never carries the plaintext key back.
        assert created.json()["api_key_masked"] == "sk-…1234"
        assert "api_key" not in created.json()

        model = await client.post(
            "/v1/operator/ai/catalog/models",
            json={
                "name": "openai/gpt-5.5",
                "provider": "openrouter",
                "context_window_tokens": 32768,
                "roles": [{"mode": "support", "purpose": "summary"}],
            },
        )
        assert model.status_code == 201, model.text
        assert model.json()["context_window_tokens"] == 32768

        models = await client.get("/v1/operator/ai/catalog/models")
        assert [item["name"] for item in models.json()] == ["openai/gpt-5.5"]
        assert models.json()[0]["context_window_tokens"] == 32768

        capacity = await client.put(
            "/v1/operator/ai/catalog/models/openai/gpt-5.5", json={"context_window_tokens": 65536}
        )
        assert capacity.status_code == 200
        assert capacity.json()["context_window_tokens"] == 65536
        unchanged = await client.put("/v1/operator/ai/catalog/models/openai/gpt-5.5", json={"supports_images": False})
        assert unchanged.json()["context_window_tokens"] == 65536
        cleared = await client.put(
            "/v1/operator/ai/catalog/models/openai/gpt-5.5", json={"context_window_tokens": None}
        )
        assert cleared.status_code == 200
        assert cleared.json()["context_window_tokens"] is None

        # Update without a key keeps the stored one.
        updated = await client.put("/v1/operator/ai/catalog/providers/openrouter", json={"enabled": False})
        assert updated.status_code == 200
        assert updated.json()["has_key"] is True

        # Model names contain a slash, which a plain {name} path param would not match — deleting
        # one must route to the right model, not 404.
        deleted = await client.delete("/v1/operator/ai/catalog/models/openai/gpt-5.5")
        assert deleted.status_code == 204, deleted.text
        remaining = await client.get("/v1/operator/ai/catalog/models")
        assert remaining.json() == []
        assert (await client.post("/v1/operator/ai/catalog/import", json={"models": []})).status_code == 200
        assert (await client.delete("/v1/operator/ai/catalog/providers/openrouter")).status_code == 204
        assert (await client.post("/v1/operator/ai/catalog/reload")).status_code == 200
        assert audit.info.call_args_list == [
            call("operator.ai_catalog", user_tid=_OWNER_TID, operation=operation, target=target)
            for operation, target in [
                ("create_provider", "openrouter"),
                ("create_model", "openai/gpt-5.5"),
                ("update_model", "openai/gpt-5.5"),
                ("update_model", "openai/gpt-5.5"),
                ("update_model", "openai/gpt-5.5"),
                ("update_provider", "openrouter"),
                ("delete_model", "openai/gpt-5.5"),
                ("import_models", "catalog"),
                ("delete_provider", "openrouter"),
                ("reload", "catalog"),
            ]
        ]
    finally:
        await client.aclose()


@pytest.mark.usefixtures("db_init")
async def test_the_catalog_is_closed_without_an_operator_token(
    monkeypatch: pytest.MonkeyPatch,
    test_redis: object,
) -> None:
    """The catalog holds provider keys, so an unauthenticated caller must be turned away."""
    monkeypatch.setattr(auth.CONFIG, "api_operator_token", _OPERATOR_TOKEN)
    client = AsyncClient(
        transport=ASGITransport(app=_app(test_redis)),
        base_url="http://panel.test",
    )
    try:
        response = await client.get("/v1/operator/ai/catalog/providers")
        assert response.status_code in (401, 403)
    finally:
        await client.aclose()


@pytest.mark.usefixtures("db_init")
async def test_the_feature_flags_flow_works_through_the_real_app(
    monkeypatch: pytest.MonkeyPatch,
    test_redis: object,
) -> None:
    audit = Mock()
    monkeypatch.setattr(flags_api, "security_log", audit)
    client = await _operator_client(monkeypatch, test_redis)
    try:
        listed = await client.get("/v1/operator/feature-flags")
        assert listed.status_code == 200
        assert any(flag["name"] == "ai_chatbot" for flag in listed.json())

        # Override a boolean flag, see it marked overridden, then reset it back to its default.
        updated = await client.put("/v1/operator/feature-flags/ai_chatbot", json={"value": False})
        assert updated.status_code == 200, updated.text
        assert updated.json()["value"] is False and updated.json()["overridden"] is True

        reset = await client.delete("/v1/operator/feature-flags/ai_chatbot")
        assert reset.status_code == 200
        assert reset.json()["overridden"] is False

        # A bad value for a constrained flag is rejected, not stored.
        bad = await client.put("/v1/operator/feature-flags/ai_translations_service_tier", json={"value": "turbo"})
        assert bad.status_code == 422

        # A rollout, then a per-chat override, each round-tripping through routing.
        rollout = await client.put("/v1/operator/feature-flags/ai_filters_jev/rollout", json={"value": True, "percentage": 20})
        assert rollout.status_code == 200 and rollout.json()["current_percentage"] == 20
        assert any(r["feature"] == "ai_filters_jev" for r in (await client.get("/v1/operator/feature-flags/rollouts")).json())
        bump = await client.post("/v1/operator/feature-flags/ai_filters_jev/rollout/bump", json={"percentage": 10})
        assert bump.status_code == 200 and bump.json()["current_percentage"] == 30
        assert (await client.delete("/v1/operator/feature-flags/ai_filters_jev/rollout")).status_code == 204

        chat = await client.put("/v1/operator/feature-flags/ai_chatbot/chat/-100777", json={"value": False})
        assert chat.status_code == 200 and chat.json()["value"] is False
        listed_chat = await client.get("/v1/operator/feature-flags/chat-overrides?chat_tid=-100777")
        assert [o["feature"] for o in listed_chat.json()] == ["ai_chatbot"]
        assert (await client.delete("/v1/operator/feature-flags/ai_chatbot/chat/-100777")).status_code == 204
        role_path = "/v1/operator/feature-flags/ai_chatbot/role/beta"
        assert (await client.put(role_path, json={"value": False})).status_code == 200
        assert (await client.delete(role_path)).status_code == 204
        assert audit.info.call_args_list == [
            call("operator.feature_flags", user_tid=_OWNER_TID, operation=operation, target=target, **details)
            for operation, target, details in [
                ("set_global", "ai_chatbot", {}),
                ("reset_global", "ai_chatbot", {}),
                ("set_rollout", "ai_filters_jev", {}),
                ("bump_rollout", "ai_filters_jev", {}),
                ("delete_rollout", "ai_filters_jev", {}),
                ("set_chat", "ai_chatbot", {"chat_tid": -100777}),
                ("delete_chat", "ai_chatbot", {"chat_tid": -100777}),
                ("set_role", "ai_chatbot", {"role": "beta"}),
                ("delete_role", "ai_chatbot", {"role": "beta"}),
            ]
        ]
    finally:
        await client.aclose()


@pytest.mark.usefixtures("db_init")
async def test_feature_flags_are_closed_without_an_operator_token(
    monkeypatch: pytest.MonkeyPatch,
    test_redis: object,
) -> None:
    monkeypatch.setattr(auth.CONFIG, "api_operator_token", _OPERATOR_TOKEN)
    client = AsyncClient(
        transport=ASGITransport(app=_app(test_redis)),
        base_url="http://panel.test",
    )
    try:
        response = await client.get("/v1/operator/feature-flags")
        assert response.status_code in (401, 403)
    finally:
        await client.aclose()


@pytest.mark.usefixtures("db_init")
@pytest.mark.parametrize("capacity", [0, -1, True, 1.5, "32768"])
@pytest.mark.parametrize("method", ["post", "put"])
async def test_catalog_api_rejects_invalid_context_capacity(
    monkeypatch: pytest.MonkeyPatch, test_redis: object, capacity: object, method: str
) -> None:
    client = await _operator_client(monkeypatch, test_redis)
    try:
        if method == "post":
            response = await client.post(
                "/v1/operator/ai/catalog/models",
                json={"name": "invalid/model", "provider": "custom", "context_window_tokens": capacity},
            )
        else:
            response = await client.put(
                "/v1/operator/ai/catalog/models/invalid/model", json={"context_window_tokens": capacity}
            )
        assert response.status_code == 422, response.text
        assert any(
            error["loc"][-1] == "context_window_tokens"
            for error in response.json()["detail"]
        )
    finally:
        await client.aclose()
