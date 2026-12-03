"""Deduplicate ai_usage documents per chat before creating the unique chat.$id index.

Affected Collections:
    - ai_usage
    - ai_usage_dedup_backup

Impact:
    - Medium risk; startup runs migrations before creating unique indexes.
    - Streams sorted by chat.$id so only one chat group is held in memory at a time.
    - Only chats with duplicate ai_usage records are archived and merged.
    - Backward drops the ai_usage_chat_unique index and restores archived snapshots.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from beanie import free_fall_migration
from bson import DBRef
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.collection import AsyncCollection

from sophie_bot.services.migrations import MigrationResources

_COLLECTION_NAME = "ai_usage"
_BACKUP_COLLECTION_NAME = "ai_usage_dedup_backup"
_UNIQUE_INDEX_NAME = "ai_usage_chat_unique"
_UNSET = object()


def _chat_ref_id(chat_value: Any) -> Any:
    if isinstance(chat_value, DBRef):
        return chat_value.id
    if isinstance(chat_value, Mapping) and "$id" in chat_value:
        return chat_value["$id"]
    return chat_value


def _merge_daily_requests(documents: list[dict[str, Any]]) -> dict[str, int]:
    merged: dict[str, int] = {}
    for document in documents:
        daily = document.get("daily_requests")
        if not isinstance(daily, Mapping):
            continue
        for day_key, count in daily.items():
            if isinstance(count, int) and not isinstance(count, bool):
                merged[str(day_key)] = merged.get(str(day_key), 0) + count
    return merged


def _merge_monthly_feature_counts(documents: list[dict[str, Any]], field_name: str) -> dict[str, dict[str, int]]:
    merged: dict[str, dict[str, int]] = {}
    for document in documents:
        monthly = document.get(field_name)
        if not isinstance(monthly, Mapping):
            continue
        for month_key, features in monthly.items():
            if not isinstance(features, Mapping):
                continue
            target_month = merged.setdefault(str(month_key), {})
            for feature_key, count in features.items():
                if isinstance(count, int) and not isinstance(count, bool):
                    target_month[str(feature_key)] = target_month.get(str(feature_key), 0) + count
    return merged


async def _deduplicate_group(
    collection: AsyncCollection[dict[str, Any]],
    backup: AsyncCollection[dict[str, Any]],
    chat_key: Any,
    documents: list[dict[str, Any]],
    *,
    session: AsyncClientSession | None,
) -> None:
    if len(documents) <= 1:
        return

    for document in documents:
        await backup.update_one(
            {"_id": document["_id"]},
            {"$setOnInsert": {"original": document, "chat_id": chat_key}},
            upsert=True,
            session=session,
        )

    archived_originals = [entry["original"] async for entry in backup.find({"chat_id": chat_key}, session=session)]
    survivor = documents[0]
    duplicate_ids = [document["_id"] for document in documents[1:]]
    await collection.update_one(
        {"_id": survivor["_id"]},
        {
            "$set": {
                "pro": any(document.get("pro") is True for document in archived_originals),
                "daily_requests": _merge_daily_requests(archived_originals),
                "monthly_requests_by_feature": _merge_monthly_feature_counts(
                    archived_originals, "monthly_requests_by_feature"
                ),
                "monthly_credits_by_feature": _merge_monthly_feature_counts(
                    archived_originals, "monthly_credits_by_feature"
                ),
            }
        },
        session=session,
    )
    await collection.delete_many({"_id": {"$in": duplicate_ids}}, session=session)


class Forward:
    """Merge duplicate ai_usage documents per chat so chat.$id can be uniquely indexed."""

    @free_fall_migration(document_models=[])
    async def migrate(self, session: AsyncClientSession | None, *, resources: MigrationResources) -> None:
        collection = resources.database.database[_COLLECTION_NAME]
        backup = resources.database.database[_BACKUP_COLLECTION_NAME]

        current_key: Any = _UNSET
        current_group: list[dict[str, Any]] = []
        cursor = collection.find({}, sort=[("chat.$id", 1), ("_id", -1)], allow_disk_use=True, session=session)
        async for document in cursor:
            chat_key = _chat_ref_id(document.get("chat"))
            if chat_key != current_key:
                await _deduplicate_group(collection, backup, current_key, current_group, session=session)
                current_key = chat_key
                current_group = [document]
            else:
                current_group.append(document)
        await _deduplicate_group(collection, backup, current_key, current_group, session=session)


class Backward:
    """Drop the unique chat.$id index and restore any archived duplicate ai_usage records."""

    @free_fall_migration(document_models=[])
    async def migrate(self, session: AsyncClientSession | None, *, resources: MigrationResources) -> None:
        collection = resources.database.database[_COLLECTION_NAME]
        backup = resources.database.database[_BACKUP_COLLECTION_NAME]
        # Index DDL cannot run inside a transaction; drop before restoring duplicates.
        if _UNIQUE_INDEX_NAME in await collection.index_information():
            await collection.drop_index(_UNIQUE_INDEX_NAME)

        async for entry in backup.find({}, session=session):
            await collection.replace_one({"_id": entry["_id"]}, entry["original"], upsert=True, session=session)
        await backup.delete_many({}, session=session)
