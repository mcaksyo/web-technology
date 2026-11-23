from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_CATALOG_INTEGER = 2_147_483_647


class GameInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    genre: str = Field(min_length=1, max_length=100)
    min_players: int = Field(ge=1, le=MAX_CATALOG_INTEGER)
    max_players: int = Field(ge=1, le=MAX_CATALOG_INTEGER)
    min_age: int = Field(ge=0, le=MAX_CATALOG_INTEGER)
    rental_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    image_url: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def validate_player_range(self) -> "GameInput":
        if self.min_players > self.max_players:
            raise ValueError("Минимальное число игроков превышает максимальное.")
        return self


class Game(GameInput):
    id: str
    status: Literal["active"] = "active"
