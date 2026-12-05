from __future__ import annotations

import importlib
from collections.abc import AsyncIterator

import pytest
from bson import DBRef, ObjectId
from fakeredis import FakeAsyncRedis
from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError

from sophie_bot.services.migrations import MigrationResources, _bind_migration_resources
from src.shared.services.db import DatabaseResources
from tests.utils.mongo_mock import AsyncMongoMockClient

migration = importlib.import_module("sophie_bot.db.migrations.20261203_084432_deduplicate_ai_usage_by_chat")


@pytest.fixture
async def resources(test_redis: FakeAsyncRedis) -> AsyncIterator[MigrationResources]:
    mongo = AsyncMongoMockClient()
    yield MigrationResources(
        database=DatabaseResources(mongo=mongo, database=mongo["ai_usage_dedup_migration"]),
        redis=test_redis,
    )
    await mongo.aclose()


async def test_ai_usage_dedup_merges_duplicates_allows_unique_index_and_rolls_back(
    resources: MigrationResources,
) -> None:
    database = resources.database.database
    collection = database["ai_usage"]
    backup = database["ai_usage_dedup_backup"]

    dup_chat_ref = DBRef("chats", ObjectId())
    unique_chat_ref = DBRef("chats", ObjectId())
    older_id, newer_id, unique_id = ObjectId(), ObjectId(), ObjectId()

    originals = [
        {
            "_id": older_id,
            "chat": dup_chat_ref,
            "pro": True,
            "daily_requests": {"2026-12-01": 2, "2026-12-02": 1},
            "monthly_requests_by_feature": {"2026-12": {"chatbot": 2, "translate": 1}},
            "monthly_credits_by_feature": {"2026-12": {"chatbot": 10, "translate": 3}},
        },
        {
            "_id": newer_id,
            "chat": dup_chat_ref,
            "pro": False,
            "daily_requests": {"2026-12-02": 4, "2026-12-03": 1},
            "monthly_requests_by_feature": {"2026-12": {"chatbot": 5}},
            "monthly_credits_by_feature": {"2026-12": {"chatbot": 25}},
        },
        {
            "_id": unique_id,
            "chat": unique_chat_ref,
            "daily_requests": {"2026-12-03": 7},
            "monthly_requests_by_feature": {"2026-12": {"chatbot": 7}},
            "monthly_credits_by_feature": {"2026-12": {"chatbot": 70}},
        },
    ]
    await collection.insert_many(originals)

    forward = _bind_migration_resources(migration.Forward.migrate, resources)
    backward = _bind_migration_resources(migration.Backward.migrate, resources)

    await forward.run(session=None)
    await forward.run(session=None)

    assert await collection.count_documents({}) == 2
    merged = await collection.find_one({"_id": newer_id})
    assert merged == {
        "_id": newer_id,
        "chat": dup_chat_ref,
        "pro": True,
        "daily_requests": {"2026-12-01": 2, "2026-12-02": 5, "2026-12-03": 1},
        "monthly_requests_by_feature": {"2026-12": {"chatbot": 7, "translate": 1}},
        "monthly_credits_by_feature": {"2026-12": {"chatbot": 35, "translate": 3}},
    }
    untouched = await collection.find_one({"_id": unique_id})
    assert untouched == originals[2]
    assert await backup.count_documents({}) == 2

    await collection.create_index([("chat.$id", ASCENDING)], unique=True, name="ai_usage_chat_unique")
    with pytest.raises(DuplicateKeyError):
        await collection.insert_one({"chat": dup_chat_ref})

    await backward.run(session=None)
    await backward.run(session=None)

    assert "ai_usage_chat_unique" not in await collection.index_information()
    assert await backup.count_documents({}) == 0
    assert await collection.find({}, sort=[("_id", 1)]).to_list(None) == originals
