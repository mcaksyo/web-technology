from datetime import date

from fastapi import APIRouter, HTTPException
from sqlmodel import select, text

from database import Database
from models import Booking, BookingInput
from services import find, money, save, service_get

router = APIRouter(prefix="/bookings", tags=["Бронирование"])


def read_copy(game_copy_id):
    copy = service_get("catalog", f"/copies/{game_copy_id}")
    game = service_get("catalog", f"/games/{copy['game_id']}")
    return copy, game


def active_rental_overlaps(game_copy_id, start_date):
    rentals = service_get("rentals", f"/rentals/?game_copy_id={game_copy_id}&active=true")
    return any(start_date < date.fromisoformat(rental["due_date"]) for rental in rentals)


def booking_overlaps(session, game_copy_id, start_date, end_date):
    overlap = select(Booking.id).where(
        Booking.game_copy_id == game_copy_id,
        Booking.status == "confirmed",
        Booking.start_date < end_date,
        Booking.end_date > start_date,
    )
    return session.exec(overlap).first() is not None


@router.get("/availability")
def availability(game_copy_id: int, start_date: date, end_date: date, session: Database):
    if start_date < date.today() or end_date <= start_date:
        raise HTTPException(422, "Начало должно быть сегодня или позже, окончание — после начала")
    copy, game = read_copy(game_copy_id)
    available = (
        copy["status"] == "available"
        and game["status"] == "active"
        and not active_rental_overlaps(game_copy_id, start_date)
        and not booking_overlaps(session, game_copy_id, start_date, end_date)
    )
    return {"available": available}


@router.post("/", status_code=201, response_model=Booking)
def create_booking(data: BookingInput, session: Database):
    if data.start_date < date.today():
        raise HTTPException(422, "Дата начала бронирования уже прошла")
    user = service_get("users", f"/users/{data.user_id}")
    copy, game = read_copy(data.game_copy_id)
    if user["status"] != "active" or copy["status"] != "available" or game["status"] != "active":
        raise HTTPException(409, "Пользователь или экземпляр недоступен для бронирования")
    if active_rental_overlaps(data.game_copy_id, data.start_date):
        raise HTTPException(409, "Экземпляр находится в аренде на запрошенные даты")

    price = (data.end_date - data.start_date).days * money(game["rental_price"])
    if price > money("99999999.99"):
        raise HTTPException(422, "Стоимость превышает допустимую сумму")
    session.exec(text("BEGIN IMMEDIATE"))
    if booking_overlaps(session, data.game_copy_id, data.start_date, data.end_date):
        raise HTTPException(409, "Экземпляр уже забронирован на эти даты")
    return save(session, Booking(**data.model_dump(), total_price=price))


@router.get("/", response_model=list[Booking])
def list_bookings(session: Database, user_id: int | None = None, game_copy_id: int | None = None):
    query = select(Booking).order_by(Booking.id)
    if user_id is not None:
        query = query.where(Booking.user_id == user_id)
    if game_copy_id is not None:
        query = query.where(Booking.game_copy_id == game_copy_id)
    return session.exec(query).all()


@router.get("/{booking_id}", response_model=Booking)
def get_booking(booking_id: int, session: Database):
    return find(session, Booking, booking_id)


@router.patch("/{booking_id}/cancel", response_model=Booking)
def cancel_booking(booking_id: int, session: Database):
    booking = find(session, Booking, booking_id)
    if booking.status == "cancelled":
        return booking
    rentals = service_get("rentals", f"/rentals/?booking_id={booking_id}")
    if rentals:
        raise HTTPException(409, "По бронированию уже оформлена аренда")
    payments = service_get("payments", f"/payments/?booking_id={booking_id}")
    if any(payment["status"] != "refunded" for payment in payments):
        raise HTTPException(409, "Для отмены требуется полный возврат оплаты")
    booking.status = "cancelled"
    return save(session, booking)
