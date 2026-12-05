from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from beanie import Document, init_beanie
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from src.shared.config import Config


@dataclass(slots=True)
class DatabaseResources:
    mongo: AsyncMongoClient
    database: AsyncDatabase
    initialization_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    initialized: bool = False


@asynccontextmanager
async def open_database(config: Config) -> AsyncGenerator[DatabaseResources]:
    mongo = AsyncMongoClient(config.mongo_host, config.mongo_port)
    try:
        resources = DatabaseResources(mongo=mongo, database=mongo[config.mongo_db])
        yield resources
    finally:
        await mongo.close()


async def init_db(
    database: AsyncDatabase,
    document_models: Sequence[type[Document]],
    *,
    config: Config,
    skip_indexes: bool | None = None,
) -> None:
    """Initialize Beanie against the explicitly owned database."""
    if skip_indexes is None:
        skip_indexes = config.mongo_skip_indexes

    await init_beanie(
        database=database,
        document_models=document_models,
        allow_index_dropping=config.mongo_allow_index_dropping,
        skip_indexes=skip_indexes,
    )
