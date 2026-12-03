"""Seed default OpenRouter Gemini image generation model for unconfigured chat modes.

Affected Collections:
    - ai_catalog_provider
    - ai_catalog_model
    - ai_image_generation_seed_backup

Impact:
    - Low risk; adds ``google/gemini-3.1-flash-lite-image`` on the ``openrouter`` provider for
      any supported mode (support, entertainment, moderation, sophie_pm) that does not already
      have an enabled ``image_generation`` role configured.
    - Existing operator models, roles, disabled flags, and provider keys are preserved.
    - Backward removes only unchanged rows or roles added by this migration; operator edits
      and provider keys are retained.
    - Startup loads the catalog after migrations commit; no Redis invalidation is needed here.
"""

from __future__ import annotations

from beanie import free_fall_migration
from bson import ObjectId
from pymongo.asynchronous.client_session import AsyncClientSession

from sophie_bot.services.migrations import MigrationResources

MODEL_NAME = "google/gemini-3.1-flash-lite-image"
_BACKUP_COLLECTION = "ai_image_generation_seed_backup"
_IMAGE_MODES = ("support", "entertainment", "moderation", "sophie_pm")


class Forward:
    """Register google/gemini-3.1-flash-lite-image for any mode lacking an image_generation role."""

    @free_fall_migration(document_models=[])
    async def migrate(self, session: AsyncClientSession | None, *, resources: MigrationResources) -> None:
        database = resources.database.database
        providers = database["ai_catalog_provider"]
        models = database["ai_catalog_model"]
        backup = database[_BACKUP_COLLECTION]

        provider = await providers.find_one({"name": "openrouter"}, session=session)
        if provider is not None and provider.get("kind") != "openrouter":
            return

        configured_modes: set[str] = set()
        async for existing in models.find({"enabled": {"$ne": False}}, {"roles": 1}, session=session):
            for role in existing.get("roles") or ():
                if role.get("purpose") == "image_generation" and role.get("mode") in _IMAGE_MODES:
                    configured_modes.add(role["mode"])

        missing_modes = [mode for mode in _IMAGE_MODES if mode not in configured_modes]
        if not missing_modes:
            return

        original = await models.find_one({"name": MODEL_NAME}, session=session)
        if original is not None and (original.get("provider") != "openrouter" or original.get("enabled") is False):
            return

        existing_roles = (original.get("roles") or []) if original is not None else []
        roles_to_add = [
            {"mode": mode, "purpose": "image_generation"}
            for mode in missing_modes
            if not any(
                role.get("mode") == mode and role.get("purpose") == "image_generation" for role in existing_roles
            )
        ]
        if not roles_to_add:
            return

        provider_doc = {
            "_id": ObjectId(),
            "name": "openrouter",
            "kind": "openrouter",
            "api_key": "",
            "enabled": True,
        }
        model_doc = (
            {**original, "roles": [*existing_roles, *roles_to_add]}
            if original is not None
            else {
                "_id": ObjectId(),
                "name": MODEL_NAME,
                "provider": "openrouter",
                "supports_reasoning": False,
                "supports_images": True,
                "enabled": provider.get("enabled", True) if provider is not None else True,
                "roles": roles_to_add,
            }
        )
        await backup.update_one(
            {"_id": MODEL_NAME},
            {
                "$setOnInsert": {
                    "original": original,
                    "seeded_model": model_doc,
                    "seeded_provider": provider_doc if provider is None else None,
                    "added_roles": roles_to_add,
                }
            },
            upsert=True,
            session=session,
        )
        snapshot = await backup.find_one({"_id": MODEL_NAME}, session=session)
        assert snapshot is not None

        if snapshot["seeded_provider"] is not None:
            await providers.update_one(
                {"name": "openrouter"},
                {"$setOnInsert": snapshot["seeded_provider"]},
                upsert=True,
                session=session,
            )
        if snapshot["original"] is None:
            await models.update_one(
                {"name": MODEL_NAME},
                {"$setOnInsert": snapshot["seeded_model"]},
                upsert=True,
                session=session,
            )
        else:
            await models.update_one(
                {"_id": snapshot["original"]["_id"]},
                {"$addToSet": {"roles": {"$each": snapshot["added_roles"]}}},
                session=session,
            )


class Backward:
    """Restore unchanged seeded state while preserving operator edits and provider keys."""

    @free_fall_migration(document_models=[])
    async def migrate(self, session: AsyncClientSession | None, *, resources: MigrationResources) -> None:
        database = resources.database.database
        models = database["ai_catalog_model"]
        providers = database["ai_catalog_provider"]
        backup = database[_BACKUP_COLLECTION]

        snapshot = await backup.find_one({"_id": MODEL_NAME}, session=session)
        if snapshot is None:
            return

        seeded_model = snapshot["seeded_model"]
        current_model = await models.find_one({"_id": seeded_model["_id"]}, session=session)
        if snapshot["original"] is None:
            if current_model == seeded_model:
                await models.delete_one({"_id": seeded_model["_id"]}, session=session)
        elif current_model is not None:
            if current_model == seeded_model:
                await models.replace_one({"_id": seeded_model["_id"]}, snapshot["original"], session=session)
            else:
                added_keys = {(role["mode"], role["purpose"]) for role in snapshot["added_roles"]}
                remaining_roles = [
                    role
                    for role in (current_model.get("roles") or [])
                    if (role.get("mode"), role.get("purpose")) not in added_keys
                ]
                await models.update_one(
                    {"_id": seeded_model["_id"]},
                    {"$set": {"roles": remaining_roles}},
                    session=session,
                )

        seeded_provider = snapshot["seeded_provider"]
        if (
            seeded_provider is not None
            and await models.count_documents({"provider": "openrouter"}, session=session) == 0
        ):
            current_provider = await providers.find_one({"_id": seeded_provider["_id"]}, session=session)
            if current_provider == seeded_provider:
                await providers.delete_one({"_id": seeded_provider["_id"]}, session=session)

        await backup.delete_one({"_id": MODEL_NAME}, session=session)
