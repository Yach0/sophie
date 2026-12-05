from __future__ import annotations

import asyncio
import importlib
import json
import sys
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from beanie import free_fall_migration
from beanie.migrations.controllers.base import BaseMigrationController
from bson import DBRef, ObjectId
from fakeredis import FakeAsyncRedis, FakeRedis, FakeServer
from pymongo.errors import DuplicateKeyError, InvalidName

from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.db.models.ai.ai_moderator import AIModeratorModel, DetectionLevel
from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.db.models.migrations import MigrationState
from sophie_bot.services import migrations as migration_service
from sophie_bot.services.migrations import MigrationResources, _bind_migration_resources
from src.shared.config import CONFIG
from src.shared.services import db as database_service
from src.shared.services.db import DatabaseResources
from src.telegram.modules.ai.utils.moderation.categories import ModerationCategory
from src.telegram.modules.ai.utils.moderation.settings import get_enabled, set_category_level
from tests.utils.db_fixture import MOCK_MONGO, initialize_beanie
from tests.utils.mongo_mock import AsyncMongoMockClient
from tools import migration_helper


class ClosingMongo(AsyncMongoMockClient):
    close_count = 0

    async def close(self) -> None:
        self.close_count += 1
        await self.aclose()


class ClosingRedis(FakeAsyncRedis):
    close_count = 0

    async def aclose(self, close_connection_pool: bool | None = None) -> None:
        self.close_count += 1
        await super().aclose(close_connection_pool=close_connection_pool)


@pytest.fixture
async def cli_scenario(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    db_init: Any,
) -> AsyncIterator[SimpleNamespace]:
    mongo = ClosingMongo()
    redis_server = FakeServer()
    name = "20260908_000000_cli_regression"
    (tmp_path / f"{name}.py").touch()
    config = CONFIG.model_copy(
        update={
            "mongo_db": "migration_cli",
            "migrations_path": str(tmp_path),
            "run_migrations_on_startup": False,
            "mongo_skip_indexes": False,
            "migration_use_transactions": False,
        }
    )
    scenario = SimpleNamespace(
        mongo=mongo,
        database=mongo[config.mongo_db],
        redis=FakeRedis(server=redis_server),
        redis_clients=[],
        migration_name=name,
        fail_migration=False,
    )

    class Forward:
        @free_fall_migration(document_models=[])
        async def apply(self, session: Any, *, resources: MigrationResources) -> None:
            if scenario.fail_migration:
                raise RuntimeError("migration failed")
            await resources.database.database["cli_probe"].insert_one({"_id": "probe", "applied": True})
            await resources.redis.set("cli_probe", "forward")

    class Backward:
        @free_fall_migration(document_models=[])
        async def revert(self, session: Any, *, resources: MigrationResources) -> None:
            await resources.database.database["cli_probe"].delete_one({"_id": "probe"})
            await resources.redis.set("cli_probe", "backward")

    module = ModuleType(f"sophie_bot.db.migrations.{name}")
    module.Forward = Forward
    module.Backward = Backward
    monkeypatch.setitem(sys.modules, module.__name__, module)

    def create_redis(_config: Any) -> ClosingRedis:
        redis = ClosingRedis(server=redis_server)
        scenario.redis_clients.append(redis)
        return redis

    monkeypatch.setattr(migration_helper, "CONFIG", config)
    monkeypatch.setattr(migration_service, "CONFIG", config)
    monkeypatch.setattr(database_service, "AsyncMongoClient", lambda *_args: mongo)
    monkeypatch.setattr(migration_helper, "models", [MigrationState])
    monkeypatch.setattr(migration_helper, "create_redis", create_redis)
    try:
        yield scenario
    finally:
        scenario.redis.close()
        await mongo.aclose()
        await initialize_beanie()


@pytest.mark.parametrize("command", ["up", "run", "down", "down_all", "status"])
def test_database_commands_apply_and_report_real_migration_state(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cli_scenario: SimpleNamespace,
    command: str,
) -> None:
    scenario = cli_scenario
    database = scenario.database
    if command in {"down", "down_all", "status"}:
        asyncio.run(database["migration_states"].insert_one({"name": scenario.migration_name}))
        asyncio.run(database["cli_probe"].insert_one({"_id": "probe", "applied": True}))
    arguments = ["migration_helper.py", command]
    if command in {"run", "down"}:
        arguments.append(scenario.migration_name)
    monkeypatch.setattr(sys, "argv", arguments)

    migration_helper.main()

    state = asyncio.run(database["migration_states"].find_one({"name": scenario.migration_name}))
    probe = asyncio.run(database["cli_probe"].find_one({"_id": "probe"}))
    if command == "status":
        status = json.loads(capsys.readouterr().out)
        assert status["applied_migrations"] == [scenario.migration_name]
        assert status["pending_migrations"] == []
        assert status["applied"] == 1
        assert state is not None and probe is not None
        assert scenario.redis.get("cli_probe") is None
    elif command in {"up", "run"}:
        assert state is not None and state["name"] == scenario.migration_name
        assert probe == {"_id": "probe", "applied": True}
        assert scenario.redis.get("cli_probe") == b"forward"
    else:
        assert state is None and probe is None
        assert scenario.redis.get("cli_probe") == b"backward"
    assert "name_1" not in asyncio.run(database["migration_states"].index_information())
    assert scenario.mongo.close_count == 1
    assert [redis.close_count for redis in scenario.redis_clients] == [1]


@pytest.mark.parametrize("failure", ["database", "redis", "initialization", "migration"])
def test_database_command_failures_close_every_acquired_client(
    monkeypatch: pytest.MonkeyPatch,
    cli_scenario: SimpleNamespace,
    failure: str,
) -> None:
    scenario = cli_scenario
    if failure == "database":

        def fail_database(_mongo: ClosingMongo, _name: str) -> None:
            raise InvalidName("invalid database name")

        monkeypatch.setattr(ClosingMongo, "__getitem__", fail_database)
    elif failure == "redis":

        def fail_redis(_config: Any) -> None:
            raise RuntimeError("Redis creation failed")

        monkeypatch.setattr(migration_helper, "create_redis", fail_redis)
    elif failure == "initialization":
        monkeypatch.setattr(database_service, "init_beanie", AsyncMock(side_effect=RuntimeError("Beanie failed")))
    else:
        scenario.fail_migration = True
    monkeypatch.setattr(sys, "argv", ["migration_helper.py", "up"])

    with pytest.raises(SystemExit) as error:
        migration_helper.main()

    assert error.value.code == 1
    assert scenario.mongo.close_count == 1
    assert [redis.close_count for redis in scenario.redis_clients] == ([] if failure in {"database", "redis"} else [1])
    assert asyncio.run(scenario.database["migration_states"].find_one({"name": scenario.migration_name})) is None
    assert asyncio.run(scenario.database["cli_probe"].find_one({"_id": "probe"})) is None


async def _run_migration(
    controller: BaseMigrationController,
    db_init: Any,
    test_redis: FakeAsyncRedis,
) -> None:
    resources = MigrationResources(
        database=DatabaseResources(mongo=MOCK_MONGO, database=db_init, initialized=True),
        redis=test_redis,
    )
    await _bind_migration_resources(controller, resources).run(None)


def _moderator_settings_migration() -> ModuleType:
    return importlib.import_module("sophie_bot.db.migrations.20261014_024240_normalize_ai_moderator_settings")


def _unset_ai_moderator_null_enabled_migration() -> ModuleType:
    return importlib.import_module("sophie_bot.db.migrations.20261020_103630_unset_ai_moderator_null_enabled")


@pytest.mark.parametrize("enabled", [None, "missing", True, False])
async def test_moderator_rollback_after_first_category_configuration(
    db_init: Any, test_redis: FakeAsyncRedis, enabled: bool | str | None
) -> None:
    migration = _moderator_settings_migration()
    collection = db_init["ai_moderator"]
    backup = db_init["ai_moderator_upgrade_backup"]
    await collection.delete_many({})
    await backup.delete_many({})
    originals = [
        {"_id": ObjectId(), "chat": DBRef("chats", ObjectId()), "enabled": True},
        {"_id": ObjectId(), "chat": DBRef("chats", ObjectId()), "enabled": False},
        {"_id": ObjectId(), "chat": DBRef("chats", ObjectId()), "enabled": None},
        {"_id": ObjectId(), "chat": DBRef("chats", ObjectId())},
    ]
    await collection.insert_many(originals)
    await _run_migration(migration.Forward.migrate, db_init, test_redis)

    await ChatModel(
        tid=987654321,
        type=ChatType.private,
        first_name_or_title="Moderator migration",
        username=None,
        is_bot=False,
        last_saw=datetime.now(UTC),
    ).insert()
    chat = await ChatModel.get_by_tid(987654321)
    assert chat is not None
    assert await AIModeratorModel.find_one(AIModeratorModel.chat.id == chat.iid) is None
    settings = await set_category_level(chat, ModerationCategory.PII, DetectionLevel.HIGH)
    assert settings.enabled is None
    assert await backup.find_one({"_id": settings.id}) is None
    if enabled == "missing":
        await collection.update_one({"_id": settings.id}, {"$unset": {"enabled": ""}})
    elif isinstance(enabled, bool):
        await AIModeratorModel.set_state(chat, enabled)
    configured = await collection.find_one({"_id": settings.id})
    assert configured is not None

    await _run_migration(migration.Backward.migrate, db_init, test_redis)

    expected_enabled = enabled if isinstance(enabled, bool) else True
    assert await collection.find_one({"_id": settings.id}) == {**configured, "enabled": expected_enabled}
    assert (
        await collection.find({"_id": {"$in": [document["_id"] for document in originals]}}).to_list(None) == originals
    )
    assert await backup.count_documents({}) == 0
    await collection.delete_many({})
    await chat.delete()


async def test_moderator_migration_normalizes_legacy_defaults_and_preserves_false(
    db_init: Any, test_redis: FakeAsyncRedis
) -> None:
    migration = _moderator_settings_migration()
    collection = db_init["ai_moderator"]
    backup = db_init["ai_moderator_upgrade_backup"]
    await collection.delete_many({})
    await backup.delete_many({})
    legacy_true = {"chat": DBRef("chats", ObjectId()), "enabled": True, "pii": "high"}
    legacy_false = {"chat": DBRef("chats", ObjectId()), "enabled": False, "pii": "low"}
    missing_enabled = {"chat": DBRef("chats", ObjectId()), "sexual": "off"}
    inserted = await collection.insert_many([legacy_true, legacy_false, missing_enabled])
    originals = await collection.find({}).to_list(None)
    # Retry after a process stopped between archiving and applying the change.
    await backup.insert_one({"_id": inserted.inserted_ids[0], "original": originals[0], "applied": False})
    await _run_migration(migration.Forward.migrate, db_init, test_redis)
    assert "enabled" not in (await collection.find_one({"_id": inserted.inserted_ids[0]}))
    assert (await collection.find_one({"_id": inserted.inserted_ids[1]}))["enabled"] is False
    assert "enabled" not in (await collection.find_one({"_id": inserted.inserted_ids[2]}))
    migrated_default = await AIModeratorModel.get(inserted.inserted_ids[0])
    migrated_off = await AIModeratorModel.get(inserted.inserted_ids[1])
    assert migrated_default is not None and migrated_default.pii.value == "high"
    assert not get_enabled(migrated_default, AIMode.entertainment)
    assert get_enabled(migrated_default, AIMode.support)
    assert migrated_off is not None and not get_enabled(migrated_off, AIMode.support)
    # A genuinely explicit control written after upgrade must survive a retry.
    await collection.update_one({"_id": inserted.inserted_ids[0]}, {"$set": {"enabled": True}})
    await _run_migration(migration.Forward.migrate, db_init, test_redis)
    assert (await collection.find_one({"_id": inserted.inserted_ids[0]}))["enabled"] is True
    await _run_migration(migration.Backward.migrate, db_init, test_redis)
    assert await collection.find({}).to_list(None) == originals
    assert await backup.count_documents({}) == 0
    await collection.delete_many({})


async def test_moderator_migration_repairs_duplicates_before_unique_index_and_rolls_back(
    db_init: Any, test_redis: FakeAsyncRedis
) -> None:
    migration = _moderator_settings_migration()
    collection = db_init["ai_moderator"]
    backup = db_init["ai_moderator_upgrade_backup"]
    await collection.delete_many({})
    await backup.delete_many({})
    chat_ref = DBRef("chats", ObjectId())
    older_id, newer_id = ObjectId(), ObjectId()
    originals = [
        {"_id": older_id, "chat": chat_ref, "enabled": False, "pii": "low"},
        {"_id": newer_id, "chat": chat_ref, "enabled": True, "pii": "high"},
    ]
    await collection.insert_many(originals)
    await _run_migration(migration.Forward.migrate, db_init, test_redis)
    assert await collection.find({"chat": chat_ref}).to_list(None) == [{**originals[1], "enabled": False}]
    await collection.create_index("chat", unique=True, name="moderator_chat_unique")
    with pytest.raises(DuplicateKeyError):
        await collection.insert_one({"chat": chat_ref})
    await _run_migration(migration.Forward.migrate, db_init, test_redis)
    await _run_migration(migration.Backward.migrate, db_init, test_redis)
    assert await collection.find({}, sort=[("_id", 1)]).to_list(None) == originals
    await _run_migration(migration.Backward.migrate, db_init, test_redis)
    assert await collection.count_documents({}) == 2
    await collection.delete_many({})


async def test_unset_ai_moderator_null_enabled_migration(db_init: Any, test_redis: FakeAsyncRedis) -> None:
    from pydantic import BaseModel

    class LegacyAIModeratorModel(BaseModel):
        enabled: bool = True
        sexual: str = "normal"

    migration = _unset_ai_moderator_null_enabled_migration()
    collection = db_init["ai_moderator"]
    await collection.delete_many({})

    chat_ref = DBRef("chats", ObjectId())
    doc_null = {"_id": ObjectId(), "chat": chat_ref, "enabled": None, "sexual": "normal"}
    doc_true = {"_id": ObjectId(), "chat": chat_ref, "enabled": True, "sexual": "normal"}
    doc_false = {"_id": ObjectId(), "chat": chat_ref, "enabled": False, "sexual": "normal"}
    doc_missing = {"_id": ObjectId(), "chat": chat_ref, "sexual": "normal"}
    await collection.insert_many([doc_null, doc_true, doc_false, doc_missing])

    # Pre-migration: verifying that doc_null reproduces the legacy stable crash
    with pytest.raises(Exception) as exc_info:
        LegacyAIModeratorModel.model_validate(await collection.find_one({"_id": doc_null["_id"]}))
    assert "Input should be a valid boolean" in str(exc_info.value)

    # Run Forward migration
    await _run_migration(migration.Forward.migrate, db_init, test_redis)

    res_null = await collection.find_one({"_id": doc_null["_id"]})
    res_true = await collection.find_one({"_id": doc_true["_id"]})
    res_false = await collection.find_one({"_id": doc_false["_id"]})
    res_missing = await collection.find_one({"_id": doc_missing["_id"]})

    assert "enabled" not in res_null
    assert res_true["enabled"] is True
    assert res_false["enabled"] is False
    assert "enabled" not in res_missing

    # Post-migration: legacy model loads without error and defaults to True
    legacy_loaded = LegacyAIModeratorModel.model_validate(res_null)
    assert legacy_loaded.enabled is True

    # Modern model loads without error and evaluates to None
    modern_loaded = await AIModeratorModel.get(doc_null["_id"])
    assert modern_loaded is not None
    assert modern_loaded.enabled is None

    # Run Backward migration
    await _run_migration(migration.Backward.migrate, db_init, test_redis)

    rolled_null = await collection.find_one({"_id": doc_null["_id"]})
    rolled_true = await collection.find_one({"_id": doc_true["_id"]})
    rolled_false = await collection.find_one({"_id": doc_false["_id"]})
    rolled_missing = await collection.find_one({"_id": doc_missing["_id"]})

    assert rolled_null["enabled"] is None
    assert rolled_true["enabled"] is True
    assert rolled_false["enabled"] is False
    assert rolled_missing["enabled"] is None
    await collection.delete_many({})
