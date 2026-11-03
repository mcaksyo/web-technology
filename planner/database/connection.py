from collections.abc import AsyncIterator

from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic_settings import BaseSettings, SettingsConfigDict

from models.events import Event
from models.users import User


class Settings(BaseSettings):
    database_url: str = "mongodb://127.0.0.1:27017/planner"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()


async def initialize_database() -> None:
    client = AsyncIOMotorClient(settings.database_url, serverSelectionTimeoutMS=3000)
    await client.admin.command("ping")
    await init_beanie(
        database=client.get_default_database(),
        document_models=[Event, User],
    )


async def get_database_client() -> AsyncIterator[AsyncIOMotorClient]:
    client = AsyncIOMotorClient(settings.database_url)
    try:
        yield client
    finally:
        client.close()
