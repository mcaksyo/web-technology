import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta
from decimal import Decimal
from hashlib import scrypt
from socket import socket
from threading import Barrier

import httpx
import pytest

from conftest import TODAY, serve


PROFILE = {"name": "Тестовый арендатор", "email": "renter@example.com", "password": "sample-password"}
GAME = {
    "name": "Каркассон", "description": "Настольная игра с тайлами", "genre": "Стратегия",
    "min_players": 2, "max_players": 5, "min_age": 7, "rental_price": "350.50",
}
RETURN_CONDITION = "хорошее"
PAYMENT = {"payment_method": "карта"}


def result(response, expected=200):
    assert response.status_code == expected, response.text
    return response.json()


def day(offset):
    return (TODAY + timedelta(days=offset)).isoformat()


@pytest.fixture
def booking_data(live):
    user = result(live["users"].post("/users/", json=PROFILE), 201)
    game = result(live["catalog"].post("/games/", json={**GAME, "copy_count": 1}), 201)
    copy, = result(live["catalog"].get(f"/games/{game['id']}/copies"))
    return {
        "user_id": user["id"], "game_copy_id": copy["id"],
        "start_date": day(0), "end_date": day(2),
    }


@pytest.fixture
def booking(live, booking_data):
    return result(live["bookings"].post("/bookings/", json=booking_data), 201)


def test_users_password_hash_and_unique_email(live, data_dir):
    users = live["users"]
    first = result(users.post("/users/", json=PROFILE), 201)
    second_profile = {**PROFILE, "email": "another@example.com"}
    second = result(users.post("/users/", json=second_profile), 201)
    assert users.post("/users/", json=PROFILE).status_code == 409
    assert users.post("/users/", json={**PROFILE, "email": "bad-email"}).status_code == 422
    assert result(users.get(f"/users/{first['id']}")) == first
    assert result(users.get("/users/")) == [first, second]
    for payload in (first, second):
        assert {"password", "password_hash"}.isdisjoint(payload)

    with closing(sqlite3.connect(data_dir / "users.db")) as db:
        hashes = db.execute("SELECT password_hash FROM users ORDER BY id").fetchall()
    salts = set()
    for (stored_hash,) in hashes:
        salt_hex, digest_hex = stored_hash.split(":")
        salt = bytes.fromhex(salt_hex)
        assert len(salt) == 16
        assert scrypt(PROFILE["password"].encode(), salt=salt, n=16384, r=8, p=1).hex() == digest_hex
        salts.add(salt)
    assert len(salts) == 2


def test_catalog_validation_and_persistence_after_restart(data_dir):
    with serve("catalog") as url, httpx.Client(base_url=url) as catalog:
        assert catalog.post("/games/", json={**GAME, "max_players": 1}).status_code == 422
        game = result(catalog.post("/games/", json=GAME), 201)
        path = f"/games/{game['id']}"
        copy, = result(catalog.put(f"{path}/copy-count", json={"count": 1}))
        assert copy["inventory_number"] == "КАРКАССОН-001"
        assert "condition" not in copy
        assert result(catalog.put(f"{path}/copy-count", json={"count": 1})) == [copy]
        assert catalog.put("/games/999/copy-count", json={"count": 1}).status_code == 404
        updated = result(catalog.put(path, json={**GAME, "rental_price": "375.25"}))
        assert updated["rental_price"] == "375.25"
        assert result(catalog.get("/games/", params={"genre": GAME["genre"]})) == [updated]

    with serve("catalog") as url, httpx.Client(base_url=url) as catalog:
        assert result(catalog.get(path)) == updated
        assert result(catalog.get(f"{path}/copies")) == [copy]
        assert catalog.delete(path).status_code == 204
        assert result(catalog.get("/games/")) == []
        archived = {**updated, "status": "archived"}
        assert result(catalog.get(path)) == archived
        assert result(catalog.get("/games/", params={"archived": True, "genre": GAME["genre"]})) == [archived]
        assert result(catalog.patch(f"{path}/restore")) == updated
        assert result(catalog.patch(f"{path}/restore")) == updated
        assert catalog.patch("/games/999/restore").status_code == 404
        assert result(catalog.get("/games/", params={"archived": True})) == []
        assert result(catalog.get("/games/")) == [updated]
        assert result(catalog.get(f"/copies/{copy['id']}")) == copy

    with closing(sqlite3.connect(data_dir / "catalog.db")) as db:
        assert db.execute("SELECT game_id FROM game_copies").fetchall() == [(game["id"],)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_copy_count_protects_booked_instances(live, booking_data, booking):
    catalog = live["catalog"]
    copy_id = booking_data["game_copy_id"]
    existing = result(catalog.get(f"/copies/{copy_id}"))
    path = f"/games/{existing['game_id']}/copy-count"
    copies = result(catalog.put(path, json={"count": 3}))
    assert [copy["inventory_number"] for copy in copies] == ["КАРКАССОН-001", "КАРКАССОН-002", "КАРКАССОН-003"]
    copies = result(catalog.put(path, json={"count": 1}))
    assert [copy["status"] for copy in copies] == ["available", "retired", "retired"]
    assert catalog.put(path, json={"count": 0}).status_code == 409
    assert result(catalog.get(f"/copies/{copy_id}")) == existing
    assert result(live["bookings"].get(f"/bookings/{booking['id']}")) == booking
    duplicate = result(catalog.post("/games/", json={**GAME, "copy_count": 1}), 201)
    another, = result(catalog.get(f"/games/{duplicate['id']}/copies"))
    assert another["inventory_number"] == "КАРКАССОН-004"


def test_booking_conflicts_boundaries_and_cancel(live, booking_data, booking, data_dir):
    bookings_client = live["bookings"]
    path = f"/bookings/{booking['id']}"
    assert booking["status"] == "confirmed"
    assert Decimal(booking["total_price"]) == Decimal("701.00")
    assert result(bookings_client.get(path)) == booking
    period = {key: value for key, value in booking_data.items() if key != "user_id"}
    assert result(bookings_client.get("/bookings/availability", params=period)) == {"available": False}
    assert result(bookings_client.get("/bookings/availability", params={
        **period, "start_date": day(2), "end_date": day(3),
    })) == {"available": True}
    assert bookings_client.post("/bookings/", json=booking_data).status_code == 409
    assert bookings_client.post("/bookings/", json={**booking_data, "user_id": 999}).status_code == 404
    assert bookings_client.post("/bookings/", json={**booking_data, "end_date": day(0)}).status_code == 422
    adjacent = {**booking_data, "start_date": day(2), "end_date": day(3)}
    result(bookings_client.post("/bookings/", json=adjacent), 201)
    cancelled = result(bookings_client.patch(f"{path}/cancel"))
    assert cancelled["status"] == "cancelled"
    assert result(bookings_client.patch(f"{path}/cancel")) == cancelled
    result(bookings_client.post("/bookings/", json=booking_data), 201)

    with closing(sqlite3.connect(data_dir / "bookings.db")) as db:
        assert db.execute("SELECT status FROM bookings ORDER BY id").fetchall() == [
            ("cancelled",), ("confirmed",), ("confirmed",),
        ]


def test_simultaneous_bookings_create_one_record(live, booking_data, data_dir):
    ready = Barrier(2, timeout=5)
    bookings_client = live["bookings"]

    def create():
        ready.wait()
        return bookings_client.post("/bookings/", json=booking_data).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(create)
        second = pool.submit(create)
        assert sorted([first.result(), second.result()]) == [201, 409]

    with closing(sqlite3.connect(data_dir / "bookings.db")) as db:
        assert db.execute("SELECT COUNT(*) FROM bookings").fetchone() == (1,)


def test_rental_extension_return_and_ui(live, booking, booking_data, data_dir):
    rentals_client = live["rentals"]
    catalog = live["catalog"]
    issue_path = f"/rentals/from-booking/{booking['id']}"
    rental = result(rentals_client.post(issue_path), 201)
    assert rental["status"] == "issued"
    assert rental["booking_id"] == booking["id"]
    assert rentals_client.post(issue_path).status_code == 409
    path = f"/rentals/{rental['id']}"
    extension = result(rentals_client.post(f"{path}/extensions", json={"requested_date": day(3)}), 201)
    decision_path = f"{path}/extensions/{extension['id']}"
    approved = result(rentals_client.patch(decision_path, json={"approved": True}))
    assert approved["status"] == "approved"
    assert result(rentals_client.get(path))["due_date"] == day(3)
    overlap = {**booking_data, "start_date": day(2), "end_date": day(3)}
    assert live["bookings"].post("/bookings/", json=overlap).status_code == 409

    pending = result(rentals_client.post(f"{path}/extensions", json={"requested_date": day(4)}), 201)
    returned = result(rentals_client.patch(f"{path}/return", json={"condition": RETURN_CONDITION}))
    assert returned["status"] == "returned"
    assert returned["return_date"] == day(0)
    assert returned["return_condition"] == RETURN_CONDITION
    assert result(catalog.get("/overview/rentals")) == [returned]
    history = result(catalog.get(f"/overview/rentals/{rental['id']}/extensions"))
    assert [(item["id"], item["status"]) for item in history] == [
        (extension["id"], "approved"), (pending["id"], "rejected"),
    ]
    with closing(sqlite3.connect(data_dir / "rentals.db")) as db:
        assert db.execute("SELECT return_condition, status FROM rentals").fetchone() == ("хорошее", "returned")
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_payment_and_refund_limits(live, booking, data_dir):
    payments = live["payments"]
    bookings_client = live["bookings"]
    booking_id = booking["id"]
    payment = result(payments.post(f"/payments/from-booking/{booking_id}", json=PAYMENT), 201)
    assert payment["amount"] == booking["total_price"]
    assert payment["status"] == "paid"
    assert payments.post(f"/payments/from-booking/{booking_id}", json=PAYMENT).status_code == 409
    cancel_path = f"/bookings/{booking_id}/cancel"
    assert bookings_client.patch(cancel_path).status_code == 409
    path = f"/payments/{payment['id']}"
    refund_path = f"{path}/refunds"
    first = result(payments.post(refund_path, json={"amount": "100.00", "reason": "Частичный возврат"}), 201)
    assert result(payments.get(path))["status"] == "partially_refunded"
    assert payments.post(refund_path, json={"amount": "601.01", "reason": "Превышение"}).status_code == 409
    assert result(payments.get(refund_path)) == [first]
    second = result(payments.post(refund_path, json={"amount": "601.00", "reason": "Возврат остатка"}), 201)
    assert result(payments.get(path))["status"] == "refunded"
    assert result(live["catalog"].get(f"/overview{refund_path}")) == [first, second]
    assert result(bookings_client.patch(cancel_path))["status"] == "cancelled"
    with closing(sqlite3.connect(data_dir / "payments.db")) as db:
        assert db.execute("SELECT SUM(amount) FROM refunds").fetchone() == (701,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_unavailable_dependency_returns_503(live, booking_data, data_dir, monkeypatch):
    with socket() as offline:
        offline.bind(("127.0.0.1", 0))
        port = offline.getsockname()[1]
        monkeypatch.setenv("LAB2_CATALOG_URL", f"http://127.0.0.1:{port}")
        response = live["bookings"].post("/bookings/", json=booking_data)
    assert response.status_code == 503, response.text
    with closing(sqlite3.connect(data_dir / "bookings.db")) as db:
        assert db.execute("SELECT COUNT(*) FROM bookings").fetchone() == (0,)


def test_swagger_and_catalog_ui(live):
    read_paths = {
        "users": "/users/{user_id}", "catalog": "/games/{game_id}",
        "bookings": "/bookings/{booking_id}", "rentals": "/rentals/{rental_id}",
        "payments": "/payments/{payment_id}",
    }
    for service, path in read_paths.items():
        assert "get" in result(live[service].get("/openapi.json"))["paths"][path]
        assert "Swagger UI" in live[service].get("/docs").text
    catalog = live["catalog"]
    assert catalog.get("/").headers["location"] == "/ui/"
    assert "Игровая полка" in catalog.get("/ui/").text
    assert catalog.get("/ui/overview.js").status_code == 200
    assert catalog.get("/ui/overview.css").status_code == 200
    assert catalog.get("/overview/unknown").status_code == 404
    assert catalog.get("/overview/docs/users").headers["location"] == str(live["users"].base_url.join("/docs"))


def test_browser_api_persists_review_and_admin_access(live, booking, data_dir):
    catalog = live["catalog"]
    users = live["users"]
    user_id = booking["user_id"]
    access = {"role": "staff", "status": "active"}
    changed = result(catalog.patch(f"/web-api/users/users/{user_id}/access", json=access))
    assert result(users.get(f"/users/{user_id}")) == changed
    assert {key: changed[key] for key in access} == access
    assert catalog.get("/web-api/users/docs").status_code == 404
    assert catalog.post(f"/web-api/users/users/{user_id}/access", json=access).status_code == 404

    rental = result(catalog.post(f"/web-api/rentals/rentals/from-booking/{booking['id']}"), 201)
    rental_path = f"/web-api/rentals/rentals/{rental['id']}"
    review = {"user_id": user_id, "rating": 5, "comment": "Хорошая комплектация"}
    assert catalog.post(f"{rental_path}/review", json=review).status_code == 409
    result(catalog.patch(f"{rental_path}/return", json={"condition": "хорошее"}))
    assert catalog.post(f"{rental_path}/review", json={**review, "user_id": 999}).status_code == 409
    stored = result(catalog.post(f"{rental_path}/review", json=review), 201)
    assert catalog.post(f"{rental_path}/review", json=review).status_code == 409
    assert result(catalog.get("/web-api/rentals/reviews/", params={"game_id": stored["game_id"]})) == [stored]
    with closing(sqlite3.connect(data_dir / "rentals.db")) as db:
        assert db.execute("SELECT rental_id, rating FROM reviews").fetchall() == [(rental["id"], 5)]


def test_full_rental_lifecycle_across_services(live, booking):
    booking_id = booking["id"]
    user_id = booking["user_id"]
    copy_id = booking["game_copy_id"]
    user = result(live["users"].get(f"/users/{user_id}"))
    copy = result(live["catalog"].get(f"/copies/{copy_id}"))
    game = result(live["catalog"].get(f"/games/{copy['game_id']}"))
    assert user["status"] == "active"
    assert copy["status"] == "available"
    assert Decimal(booking["total_price"]) == Decimal(game["rental_price"]) * 2

    payments = live["payments"]
    payment = result(payments.post(f"/payments/from-booking/{booking_id}", json=PAYMENT), 201)
    assert (payment["booking_id"], payment["user_id"], payment["status"]) == (booking_id, user_id, "paid")
    assert payment["amount"] == booking["total_price"]

    rentals = live["rentals"]
    rental = result(rentals.post(f"/rentals/from-booking/{booking_id}"), 201)
    assert (rental["booking_id"], rental["user_id"], rental["game_copy_id"]) == (booking_id, user_id, copy_id)
    assert rental["status"] == "issued"
    path = f"/rentals/{rental['id']}"
    returned = result(rentals.patch(f"{path}/return", json={"condition": RETURN_CONDITION}))
    assert returned["status"] == "returned"
    assert result(rentals.get(path)) == returned

    payment_path = f"/payments/{payment['id']}"
    refund = result(payments.post(
        f"{payment_path}/refunds", json={"amount": payment["amount"], "reason": "Проверка возврата"},
    ), 201)
    assert refund["payment_id"] == payment["id"]
    assert result(payments.get(payment_path))["status"] == "refunded"
    assert result(payments.get(f"{payment_path}/refunds")) == [refund]
