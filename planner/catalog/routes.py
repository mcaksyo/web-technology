from pathlib import Path
from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse

from .repository import GameRepository
from .schemas import Game, GameInput

UI_DIRECTORY = Path(__file__).with_name("ui")
ui_router = APIRouter(prefix="/catalog", include_in_schema=False)
api_router = APIRouter(prefix="/api/games", tags=["Каталог настольных игр"])


def get_repository(request: Request) -> GameRepository:
    return request.app.state.games


Games = Annotated[GameRepository, Depends(get_repository)]


@ui_router.get("/")
async def catalog() -> FileResponse:
    return FileResponse(UI_DIRECTORY / "index.html")


@api_router.get("/")
async def list_games(games: Games) -> list[Game]:
    return await games.list()


@api_router.post("/", status_code=status.HTTP_201_CREATED)
async def create_game(body: GameInput, games: Games) -> Game:
    return await games.create(body)


@api_router.get("/{game_id}")
async def get_game(game_id: PydanticObjectId, games: Games) -> Game:
    game = await games.get(game_id)
    if game is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Игра не найдена.")
    return game


@api_router.put("/{game_id}")
async def update_game(game_id: PydanticObjectId, body: GameInput, games: Games) -> Game:
    game = await games.update(game_id, body)
    if game is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Игра не найдена.")
    return game
