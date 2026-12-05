from __future__ import annotations

import importlib
from collections.abc import AsyncIterator

import pytest
from fakeredis import FakeAsyncRedis

from sophie_bot.services.migrations import MigrationResources, _bind_migration_resources
from src.shared.services.db import DatabaseResources
from tests.utils.mongo_mock import AsyncMongoMockClient

migration = importlib.import_module("sophie_bot.db.migrations.20261203_184211_seed_image_generation_model")


@pytest.fixture
async def resources(test_redis: FakeAsyncRedis) -> AsyncIterator[MigrationResources]:
    mongo = AsyncMongoMockClient()
    yield MigrationResources(
        database=DatabaseResources(mongo=mongo, database=mongo["image_gen_seed_migration"]),
        redis=test_redis,
    )
    await mongo.aclose()


async def test_seed_image_generation_model_is_idempotent_and_reversible(resources: MigrationResources) -> None:
    database = resources.database.database
    await database["ai_catalog_provider"].insert_one(
        {"name": "openrouter", "kind": "openrouter", "api_key": "live-key", "enabled": True}
    )

    forward = _bind_migration_resources(migration.Forward.migrate, resources)
    backward = _bind_migration_resources(migration.Backward.migrate, resources)

    await forward.run(session=None)
    await forward.run(session=None)

    seeded = await database["ai_catalog_model"].find_one({"name": migration.MODEL_NAME})
    assert seeded is not None
    assert seeded["provider"] == "openrouter"
    assert seeded["roles"] == [
        {"mode": "support", "purpose": "image_generation"},
        {"mode": "entertainment", "purpose": "image_generation"},
        {"mode": "moderation", "purpose": "image_generation"},
        {"mode": "sophie_pm", "purpose": "image_generation"},
    ]
    provider = await database["ai_catalog_provider"].find_one({"name": "openrouter"})
    assert provider is not None and provider["api_key"] == "live-key"

    await backward.run(session=None)
    await backward.run(session=None)

    assert await database["ai_catalog_model"].find_one({"name": migration.MODEL_NAME}) is None
    provider_after = await database["ai_catalog_provider"].find_one({"name": "openrouter"})
    assert provider_after is not None and provider_after["api_key"] == "live-key"


async def test_seed_image_generation_skips_modes_already_configured_by_operator(
    resources: MigrationResources,
) -> None:
    database = resources.database.database
    await database["ai_catalog_provider"].insert_one(
        {"name": "openrouter", "kind": "openrouter", "api_key": "key", "enabled": True}
    )
    await database["ai_catalog_model"].insert_one(
        {
            "name": "google/gemini-2.5-flash-image",
            "provider": "openrouter",
            "enabled": True,
            "roles": [{"mode": "support", "purpose": "image_generation"}],
        }
    )

    await _bind_migration_resources(migration.Forward.migrate, resources).run(session=None)

    seeded = await database["ai_catalog_model"].find_one({"name": migration.MODEL_NAME})
    assert seeded is not None
    assert seeded["roles"] == [
        {"mode": "entertainment", "purpose": "image_generation"},
        {"mode": "moderation", "purpose": "image_generation"},
        {"mode": "sophie_pm", "purpose": "image_generation"},
    ]


async def test_seed_image_generation_preserves_disabled_model_and_operator_edits_on_rollback(
    resources: MigrationResources,
) -> None:
    database = resources.database.database
    disabled_model = {
        "name": migration.MODEL_NAME,
        "provider": "openrouter",
        "enabled": False,
        "roles": [],
    }
    await database["ai_catalog_model"].insert_one(disabled_model)

    await _bind_migration_resources(migration.Forward.migrate, resources).run(session=None)
    assert await database["ai_catalog_model"].find_one({"name": migration.MODEL_NAME}) == disabled_model

    await database["ai_catalog_model"].delete_one({"name": migration.MODEL_NAME})
    await _bind_migration_resources(migration.Forward.migrate, resources).run(session=None)
    await database["ai_catalog_model"].update_one(
        {"name": migration.MODEL_NAME},
        {"$set": {"extra_params": {"output_format": "webp"}}},
    )
    await _bind_migration_resources(migration.Backward.migrate, resources).run(session=None)
    preserved = await database["ai_catalog_model"].find_one({"name": migration.MODEL_NAME})
    assert preserved is not None and preserved["extra_params"] == {"output_format": "webp"}


@pytest.mark.parametrize("direction", ["Forward", "Backward"])
async def test_seed_image_generation_leaves_redis_version_for_startup(
    direction: str, resources: MigrationResources
) -> None:
    if direction == "Backward":
        await _bind_migration_resources(migration.Forward.migrate, resources).run(session=None)
    await resources.redis.set("sophie:ai:catalog_version", "17")
    controller = getattr(migration, direction).migrate
    await _bind_migration_resources(controller, resources).run(session=None)
    assert await resources.redis.get("sophie:ai:catalog_version") == b"17"
