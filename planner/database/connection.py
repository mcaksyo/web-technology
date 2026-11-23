from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pydantic_settings import BaseSettings, SettingsConfigDict

from models.events import Event
from models.users import User


class Settings(BaseSettings):
    database_url: str = "mongodb://127.0.0.1:27017/planner"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()


@asynccontextmanager
async def open_database(settings: Settings) -> AsyncIterator[AsyncIOMotorDatabase]:
    client = AsyncIOMotorClient(settings.database_url, serverSelectionTimeoutMS=3000)
    try:
        await client.admin.command("ping")
        database = client.get_default_database()
        await init_beanie(database=database, document_models=[Event, User])
        yield database
    finally:
        client.close()


async def get_database_client() -> AsyncIterator[AsyncIOMotorClient]:
    client = AsyncIOMotorClient(settings.database_url)
    try:
        yield client
    finally:
        client.close()
