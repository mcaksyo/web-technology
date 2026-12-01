from decimal import Decimal
import os
import socket
from threading import Thread
from time import monotonic, sleep
from uuid import uuid4

from bson import ObjectId
from bson.decimal128 import Decimal128
import httpx
from pymongo import MongoClient
import pytest
import uvicorn

from database.connection import settings
from main import app


@pytest.fixture(scope="module")
def live_app():
    uri = os.getenv("TEST_MONGODB_URL", "mongodb://127.0.0.1:27017")
    database_name = f"planner_test_{uuid4().hex}"
    with MongoClient(uri, serverSelectionTimeoutMS=3000) as mongo:
        mongo.admin.command("ping")
        database = mongo[database_name]
        address, separator, options = uri.partition("?")
        scheme, authority = address.split("://", 1)
        authority = authority.split("/", 1)[0]
        test_uri = f"{scheme}://{authority}/{database_name}{separator}{options}"

        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        with pytest.MonkeyPatch.context() as patch, socket.socket() as listener:
            patch.setattr(settings, "database_url", test_uri)
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
            thread.start()
            try:
                deadline = monotonic() + 10
                while not server.started and thread.is_alive() and monotonic() < deadline:
                    sleep(0.01)
                assert server.started, "Uvicorn failed to start"
                with httpx.Client(base_url=f"http://127.0.0.1:{port}") as http:
                    yield http, database
            finally:
                server.should_exit = True
                thread.join(timeout=10)
                mongo.drop_database(database_name)


@pytest.fixture
def game_input():
    return {
        "name": "Орбита УУНиТ",
        "description": "Демонстрационная карточка группы ИВТ-ПО-401Б.",
        "genre": "Стратегия",
        "min_players": 2,
        "max_players": 5,
        "min_age": 10,
        "rental_price": "350.50",
        "image_url": "https://example.com/orbita.png",
    }


def test_catalog_and_openapi(live_app):
    http, _ = live_app
    response = http.get("/catalog/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Управление каталогом" in response.text
    assert "В каталоге пока нет игр." in response.text
    assert http.get("/catalog/assets/catalog.css").status_code == 200
    assert "Swagger UI" in http.get("/docs").text
    paths = http.get("/openapi.json").json()["paths"]
    assert {"get", "post"} == paths["/api/games/"].keys()
    assert {"get", "put"} == paths["/api/games/{game_id}"].keys()


def test_jinja_form_saves_game_and_renders_html_on_the_server(live_app, game_input):
    http, database = live_app
    form = http.get("/catalog/new")
    assert form.status_code == 200
    assert 'method="post"' in form.text
    assert 'name="rental_price"' in form.text

    game_input = {**game_input, "description": "Издание <2026> & перевод"}
    response = http.post("/catalog/new", data=game_input)
    assert response.status_code == 303
    location = httpx.URL(response.headers["location"])
    game_id = location.path.rsplit("/", 1)[-1]
    detail = http.get(location)
    assert detail.status_code == 200
    assert "Игра добавлена в каталог." in detail.text
    assert 'aria-current="page"' in detail.text
    assert f'<dd data-field="id">{game_id}</dd>' in detail.text
    assert '<dd data-field="rental_price">350.50</dd>' in detail.text
    assert "Издание &lt;2026&gt; &amp; перевод" in detail.text
    assert game_input["description"] not in detail.text
    assert game_input["name"] in http.get("/catalog/").text
    assert http.get(f"/api/games/{game_id}").json() == {
        **game_input, "id": game_id, "status": "active",
    }
    assert database.games.find_one({"_id": ObjectId(game_id)})["rental_price"] == Decimal128("350.50")


def test_jinja_form_displays_validation_and_keeps_entered_data(live_app, game_input):
    http, database = live_app
    before = database.games.count_documents({})
    name = "Проверка формы"
    response = http.post("/catalog/new", data={**game_input, "name": name, "min_players": 6})
    assert response.status_code == 422
    assert "Минимум игроков не должен превышать максимум." in response.text
    assert f'value="{name}"' in response.text
    assert database.games.count_documents({}) == before


def test_jinja_edit_reuses_the_form_and_updates_the_same_record(live_app, game_input):
    http, _ = live_app
    game_id = http.post("/api/games/", json=game_input).json()["id"]
    edit_path = f"/catalog/{game_id}/edit"
    edit = http.get(edit_path)
    assert edit.status_code == 200
    assert "Редактирование игры" in edit.text
    assert 'value="350.50"' in edit.text
    response = http.post(edit_path, data={**game_input, "rental_price": "410.00"})
    assert response.status_code == 303
    detail = http.get(response.headers["location"])
    assert detail.status_code == 200
    assert "Изменения сохранены." in detail.text
    assert '<dd data-field="rental_price">410.00</dd>' in detail.text
    assert http.get(f"/api/games/{game_id}").json()["rental_price"] == "410.00"


def test_missing_game_renders_an_html_error_page(live_app):
    http, _ = live_app
    path = f"/catalog/{ObjectId()}"
    for route in (path, f"{path}/edit"):
        response = http.get(route)
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("text/html")
        assert "Игра не найдена" in response.text


def test_create_game_and_compare_http_with_database(live_app, game_input):
    http, database = live_app
    response = http.post("/api/games/", json=game_input)
    assert response.status_code == 201
    game_id = response.json()["id"]
    expected = {**game_input, "id": game_id, "status": "active"}
    assert response.json() == expected
    assert http.get(f"/api/games/{game_id}").json() == expected
    assert expected in http.get("/api/games/").json()

    stored = database.games.find_one({"_id": ObjectId(game_id)})
    expected_db = {
        **game_input,
        "_id": ObjectId(game_id),
        "status": "active",
        "rental_price": Decimal128(Decimal(game_input["rental_price"])),
    }
    assert stored == expected_db


def test_update_game_preserves_id(live_app, game_input):
    http, database = live_app
    game_id = http.post("/api/games/", json=game_input).json()["id"]
    updated = {**game_input, "max_players": 6, "rental_price": "410.00"}
    response = http.put(f"/api/games/{game_id}", json=updated)
    assert response.status_code == 200
    assert response.json() == {**updated, "id": game_id, "status": "active"}
    assert http.get(f"/api/games/{game_id}").json() == response.json()
    stored = database.games.find_one({"_id": ObjectId(game_id)})
    assert stored["max_players"] == 6
    assert stored["rental_price"] == Decimal128("410.00")


@pytest.mark.parametrize("invalid", [
    {"name": " "},
    {"rental_price": "-10.01"},
    {"rental_price": "12.345"},
    {"min_players": 6, "max_players": 5},
    {"min_age": 2**80},
])
def test_invalid_game_is_not_saved(live_app, game_input, invalid):
    http, database = live_app
    before = database.games.count_documents({})
    response = http.post("/api/games/", json={**game_input, **invalid})
    assert response.status_code == 422
    assert database.games.count_documents({}) == before


def test_game_lookup_errors(live_app, game_input):
    http, _ = live_app
    path = f"/api/games/{ObjectId()}"
    assert http.get(path).status_code == 404
    assert http.put(path, json=game_input).status_code == 404
    assert http.get("/api/games/invalid").status_code == 422


def test_existing_events(live_app):
    http, _ = live_app
    response = http.get("/")
    assert response.status_code == 303
    assert response.headers["location"] == "/event/"
    event = {
        "title": "Презентация проектов",
        "description": "УУНиТ",
        "location": "Уфа",
        "tags": ["FastAPI"],
        "image": "https://example.com/event.png",
    }
    created = http.post("/event/new", json=event)
    assert created.status_code == 201
    record, = http.get("/event/").json()
    path = f"/event/{record['_id']}"
    assert http.get(path).json() == record
    assert http.put(path, json={"location": "УУНиТ"}).json()["location"] == "УУНиТ"
    assert http.delete(path).status_code == 200
    assert http.get(path).status_code == 404


def test_existing_user_signup_and_signin(live_app):
    http, _ = live_app
    user = {"email": "test@uunet.ru", "username": "Test", "password": "Example-Password"}
    assert http.post("/user/signup", json=user).status_code == 201
    assert http.post("/user/signup", json=user).status_code == 409
    credentials = {"email": user["email"], "password": user["password"]}
    assert http.post("/user/signin", json=credentials).status_code == 200
    assert http.post("/user/signin", json={**credentials, "password": "wrong"}).status_code == 401
