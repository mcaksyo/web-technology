from pathlib import Path

from beanie import PydanticObjectId
from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from .routes import Games
from .schemas import Game, GameInput

UI_DIRECTORY = Path(__file__).with_name("ui")
templates = Jinja2Templates(directory=UI_DIRECTORY / "templates")
ui_router = APIRouter(
    prefix="/catalog", include_in_schema=False, default_response_class=HTMLResponse
)

FIELD_LABELS = {
    "name": "Название",
    "description": "Описание",
    "genre": "Жанр",
    "min_players": "Минимум игроков",
    "max_players": "Максимум игроков",
    "min_age": "Минимальный возраст",
    "rental_price": "Аренда за сутки, ₽",
    "image_url": "Ссылка на изображение",
}

SAVE_MESSAGES = {
    "created": "Игра добавлена в каталог.",
    "updated": "Изменения сохранены.",
}


def render_catalog(
    request: Request,
    games: list[Game],
    selected: Game | None = None,
    notice: str = "",
) -> Response:
    return templates.TemplateResponse(
        request,
        "index.html",
        {"games": games, "game": selected, "notice": notice, "labels": FIELD_LABELS},
    )


def render_form(
    request: Request,
    game_id: str | None = None,
    values: dict | None = None,
    errors: list[str] | None = None,
) -> Response:
    return templates.TemplateResponse(
        request,
        "form.html",
        {"game_id": game_id, "values": values or {}, "errors": errors or []},
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT if errors else status.HTTP_200_OK,
    )


async def form_values(request: Request) -> dict[str, str]:
    async with request.form() as form:
        return {
            field: value
            for field in GameInput.model_fields
            if isinstance(value := form.get(field), str)
        }


def form_errors(error: ValidationError) -> list[str]:
    messages = []
    for issue in error.errors():
        if issue["loc"]:
            label = FIELD_LABELS[issue["loc"][0]]
            messages.append(f"Проверьте поле «{label}».")
        else:
            messages.append("Минимум игроков не должен превышать максимум.")
    return messages


def saved_redirect(request: Request, game: Game, action: str) -> RedirectResponse:
    url = request.url_for("catalog_game", game_id=game.id).include_query_params(saved=action)
    return RedirectResponse(url, status_code=status.HTTP_303_SEE_OTHER)


@ui_router.get("/", name="catalog_index")
async def catalog_index(request: Request, games: Games) -> Response:
    records = await games.list()
    return render_catalog(request, records, records[0] if records else None)


@ui_router.get("/new", name="catalog_new")
async def catalog_new(request: Request) -> Response:
    return render_form(request)


@ui_router.post("/new", name="catalog_create")
async def catalog_create(request: Request, games: Games) -> Response:
    values = await form_values(request)
    try:
        game = GameInput.model_validate(values)
    except ValidationError as error:
        return render_form(request, values=values, errors=form_errors(error))
    return saved_redirect(request, await games.create(game), "created")


@ui_router.get("/{game_id}", name="catalog_game")
async def catalog_game(
    request: Request, game_id: PydanticObjectId, games: Games, saved: str = ""
) -> Response:
    game = await games.get(game_id)
    if game is None:
        return game_not_found(request)
    return render_catalog(request, await games.list(), game, SAVE_MESSAGES.get(saved, ""))


@ui_router.get("/{game_id}/edit", name="catalog_edit")
async def catalog_edit(request: Request, game_id: PydanticObjectId, games: Games) -> Response:
    game = await games.get(game_id)
    if game is None:
        return game_not_found(request)
    return render_form(request, game.id, game.model_dump(include=set(GameInput.model_fields)))


@ui_router.post("/{game_id}/edit", name="catalog_update")
async def catalog_update(request: Request, game_id: PydanticObjectId, games: Games) -> Response:
    values = await form_values(request)
    try:
        changes = GameInput.model_validate(values)
    except ValidationError as error:
        return render_form(request, str(game_id), values, form_errors(error))
    game = await games.update(game_id, changes)
    if game is None:
        return game_not_found(request)
    return saved_redirect(request, game, "updated")


def game_not_found(request: Request) -> Response:
    return templates.TemplateResponse(
        request, "not_found.html", status_code=status.HTTP_404_NOT_FOUND
    )
