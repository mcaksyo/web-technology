from fastapi import APIRouter, HTTPException
from sqlmodel import select

from database import Database
from models import CopyFields, Game, GameCopy, GameFields
from services import find, save

router = APIRouter(tags=["Каталог"])


@router.post("/games/", status_code=201, response_model=Game)
def create_game(data: GameFields, session: Database):
    return save(session, Game.model_validate(data))


@router.get("/games/", response_model=list[Game])
def list_games(session: Database, genre: str | None = None, archived: bool = False):
    status = "archived" if archived else "active"
    query = select(Game).where(Game.status == status).order_by(Game.id)
    if genre is not None:
        query = query.where(Game.genre == genre)
    return session.exec(query).all()


@router.get("/games/{game_id}", response_model=Game)
def get_game(game_id: int, session: Database):
    return find(session, Game, game_id)


@router.put("/games/{game_id}", response_model=Game)
def update_game(game_id: int, data: GameFields, session: Database):
    return save(session, find(session, Game, game_id).sqlmodel_update(data.model_dump()))


@router.delete("/games/{game_id}", status_code=204)
def archive_game(game_id: int, session: Database):
    game = find(session, Game, game_id)
    game.status = "archived"
    save(session, game)


@router.patch("/games/{game_id}/restore", response_model=Game)
def restore_game(game_id: int, session: Database):
    game = find(session, Game, game_id)
    if game.status == "active":
        return game
    game.status = "active"
    return save(session, game)


@router.get("/games/{game_id}/copies", response_model=list[GameCopy])
def list_copies(game_id: int, session: Database):
    find(session, Game, game_id)
    return session.exec(select(GameCopy).where(GameCopy.game_id == game_id).order_by(GameCopy.id)).all()


@router.post("/games/{game_id}/copies", status_code=201, response_model=GameCopy)
def add_copy(game_id: int, data: CopyFields, session: Database):
    if find(session, Game, game_id).status != "active":
        raise HTTPException(409, "Игра в архиве")
    return save(session, GameCopy(**data.model_dump(), game_id=game_id))


@router.get("/copies/{copy_id}", response_model=GameCopy)
def get_copy(copy_id: int, session: Database):
    return find(session, GameCopy, copy_id)


@router.put("/copies/{copy_id}", response_model=GameCopy)
def update_copy(copy_id: int, data: CopyFields, session: Database):
    return save(session, find(session, GameCopy, copy_id).sqlmodel_update(data.model_dump()))
