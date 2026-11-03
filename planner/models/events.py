from typing import Optional

from beanie import Document
from pydantic import BaseModel, ConfigDict, Field


class Event(Document):
    title: str
    image: str
    description: str
    tags: list[str]
    location: str

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "title": "Презентация проектов ИВТ-ПО-401Б",
                    "image": "https://example.com/event.png",
                    "description": "Мероприятие УУНиТ группы ИВТ-ПО-401Б.",
                    "tags": ["УУНиТ", "ИВТ-ПО-401Б", "FastAPI"],
                    "location": "УУНиТ",
                }
            ]
        }
    )

    class Settings:
        name = "events"


class EventUpdate(BaseModel):
    title: Optional[str] = None
    image: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None
    location: Optional[str] = None

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"location": "Гибридный формат"}]
        }
    )
