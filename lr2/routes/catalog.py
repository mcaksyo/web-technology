from datetime import date
import re

from fastapi import APIRouter, HTTPException
from sqlmodel import Session, select, text

from database import Database
from models import CopyCount, Game, GameCopy, GameCopyRead, GameCreate, GameFields
from services import find, save, service_get

router = APIRouter(tags=["Каталог"])


def copies_for(game_id: int, session: Session):
    return session.exec(select(GameCopy).where(GameCopy.game_id == game_id).order_by(GameCopy.id)).all()


def resize_copies(game: Game, count: int, session: Session):
    copies = copies_for(game.id, session)
    current = [copy for copy in copies if copy.status != "retired"]
    change = count - len(current)
    if change == 0:
        return
    if change > 0:
        prefix = re.sub(r"[\W_]+", "-", game.name.upper()).strip("-")[:35].rstrip("-") or "ИГРА"
        used = set(session.exec(select(GameCopy.inventory_number).where(
            GameCopy.inventory_number.startswith(f"{prefix}-")
        )))
        sequence = len(copies) + 1
        for _ in range(change):
            number = f"{prefix}-{sequence:03d}"
            while number in used:
                sequence += 1
                number = f"{prefix}-{sequence:03d}"
            session.add(GameCopy(game_id=game.id, inventory_number=number))
            sequence += 1
        return

    protected = {rental["game_copy_id"] for rental in service_get("rentals", "/rentals/?active=true")}
    today = date.today()
    protected.update(
        booking["game_copy_id"]
        for booking in service_get("bookings", "/bookings/")
        if booking["status"] == "confirmed" and date.fromisoformat(booking["end_date"]) > today
    )
    removable = [copy for copy in reversed(current) if copy.id not in protected]
    to_retire = -change
    if len(removable) < to_retire:
        raise HTTPException(409, "Нельзя уменьшить количество до указанного значения: экземпляры заняты бронью или арендой")
    for copy in removable[:to_retire]:
        copy.status = "retired"


@router.post("/games/", status_code=201, response_model=Game)
def create_game(data: GameCreate, session: Database):
    session.exec(text("BEGIN IMMEDIATE"))
    game = Game.model_validate(data)
    session.add(game)
    session.flush()
    resize_copies(game, data.copy_count, session)
    return save(session, game)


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


@router.get("/games/{game_id}/copies", response_model=list[GameCopyRead])
def list_copies(game_id: int, session: Database):
    find(session, Game, game_id)
    return copies_for(game_id, session)


@router.put("/games/{game_id}/copy-count", response_model=list[GameCopyRead])
def update_copy_count(game_id: int, data: CopyCount, session: Database):
    session.exec(text("BEGIN IMMEDIATE"))
    game = find(session, Game, game_id)
    if game.status != "active":
        raise HTTPException(409, "Игра в архиве")
    resize_copies(game, data.count, session)
    save(session, game)
    return copies_for(game_id, session)


@router.get("/copies/{copy_id}", response_model=GameCopyRead)
def get_copy(copy_id: int, session: Database):
    return find(session, GameCopy, copy_id)
