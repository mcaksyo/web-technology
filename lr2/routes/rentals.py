from datetime import date

from fastapi import APIRouter, HTTPException
from sqlmodel import select, text

from database import Database
from models import ExtensionDecision, ExtensionInput, ExtensionRequest, Rental, ReturnInput, Review, ReviewInput, utc_now
from services import find, save, service_get

router = APIRouter(prefix="/rentals", tags=["Аренда"])
reviews_router = APIRouter(prefix="/reviews", tags=["Отзывы"])


@reviews_router.get("/", response_model=list[Review])
def list_reviews(session: Database, game_id: int | None = None, user_id: int | None = None):
    query = select(Review).order_by(Review.id)
    if game_id is not None:
        query = query.where(Review.game_id == game_id)
    if user_id is not None:
        query = query.where(Review.user_id == user_id)
    return session.exec(query).all()


@router.post("/{rental_id}/review", status_code=201, response_model=Review)
def create_review(rental_id: int, data: ReviewInput, session: Database):
    rental = find(session, Rental, rental_id)
    if rental.user_id != data.user_id or rental.status != "returned":
        raise HTTPException(409, "Отзыв может оставить арендатор после возврата игры")
    if not data.comment.strip():
        raise HTTPException(422, "Напишите текст отзыва")
    copy = service_get("catalog", f"/copies/{rental.game_copy_id}")
    return save(session, Review(
        rental_id=rental_id, user_id=rental.user_id, game_id=copy["game_id"],
        rating=data.rating, comment=data.comment.strip(),
    ))


@router.post("/from-booking/{booking_id}", status_code=201, response_model=Rental)
def issue_game(booking_id: int, session: Database):
    booking = service_get("bookings", f"/bookings/{booking_id}")
    issue_date = date.today()
    if booking["status"] != "confirmed" or not (
        date.fromisoformat(booking["start_date"]) <= issue_date < date.fromisoformat(booking["end_date"])
    ):
        raise HTTPException(409, "Выдача доступна в пределах подтверждённого бронирования")
    copy = service_get("catalog", f"/copies/{booking['game_copy_id']}")
    if copy["status"] != "available":
        raise HTTPException(409, "Экземпляр недоступен для выдачи")

    session.exec(text("BEGIN IMMEDIATE"))
    active = select(Rental.id).where(
        Rental.game_copy_id == booking["game_copy_id"], Rental.status == "issued"
    )
    if session.exec(active).first() is not None:
        raise HTTPException(409, "Экземпляр ещё находится в аренде")
    return save(session, Rental(
        booking_id=booking_id,
        user_id=booking["user_id"],
        game_copy_id=booking["game_copy_id"],
        issue_date=issue_date,
        due_date=date.fromisoformat(booking["end_date"]),
    ))


@router.get("/", response_model=list[Rental])
def list_rentals(
    session: Database,
    booking_id: int | None = None,
    user_id: int | None = None,
    game_copy_id: int | None = None,
    active: bool = False,
):
    query = select(Rental).order_by(Rental.id)
    if booking_id is not None:
        query = query.where(Rental.booking_id == booking_id)
    if user_id is not None:
        query = query.where(Rental.user_id == user_id)
    if game_copy_id is not None:
        query = query.where(Rental.game_copy_id == game_copy_id)
    if active:
        query = query.where(Rental.status == "issued")
    return session.exec(query).all()


@router.get("/{rental_id}", response_model=Rental)
def get_rental(rental_id: int, session: Database):
    return find(session, Rental, rental_id)


@router.patch("/{rental_id}/return", response_model=Rental)
def return_game(rental_id: int, data: ReturnInput, session: Database):
    session.exec(text("BEGIN IMMEDIATE"))
    rental = find(session, Rental, rental_id)
    if rental.status != "issued":
        raise HTTPException(409, "Аренда уже закрыта")
    rental.return_date = date.today()
    rental.return_condition = data.condition
    rental.status = "returned"
    pending = select(ExtensionRequest).where(
        ExtensionRequest.rental_id == rental_id, ExtensionRequest.status == "pending"
    )
    for extension in session.exec(pending):
        extension.status = "rejected"
        extension.reviewed_at = utc_now()
    return save(session, rental)


@router.get("/{rental_id}/extensions", response_model=list[ExtensionRequest])
def list_extensions(rental_id: int, session: Database):
    find(session, Rental, rental_id)
    query = select(ExtensionRequest).where(ExtensionRequest.rental_id == rental_id)
    return session.exec(query.order_by(ExtensionRequest.id)).all()


@router.post("/{rental_id}/extensions", status_code=201, response_model=ExtensionRequest)
def request_extension(rental_id: int, data: ExtensionInput, session: Database):
    session.exec(text("BEGIN IMMEDIATE"))
    rental = find(session, Rental, rental_id)
    if rental.status != "issued" or data.requested_date <= max(rental.due_date, date.today()):
        raise HTTPException(409, "Нужна открытая аренда и новая дата позже текущего срока и сегодня")
    pending = select(ExtensionRequest.id).where(
        ExtensionRequest.rental_id == rental_id, ExtensionRequest.status == "pending"
    )
    if session.exec(pending).first() is not None:
        raise HTTPException(409, "Запрос на продление уже ожидает рассмотрения")
    return save(session, ExtensionRequest(rental_id=rental_id, requested_date=data.requested_date))


@router.patch("/{rental_id}/extensions/{request_id}", response_model=ExtensionRequest)
def review_extension(rental_id: int, request_id: int, data: ExtensionDecision, session: Database):
    session.exec(text("BEGIN IMMEDIATE"))
    rental = find(session, Rental, rental_id)
    request = find(session, ExtensionRequest, request_id)
    if request.rental_id != rental_id:
        raise HTTPException(404, "Запрос на продление не найден в этой аренде")
    if request.status != "pending" or rental.status != "issued":
        raise HTTPException(409, "Запрос уже рассмотрен или аренда закрыта")

    if data.approved:
        if request.requested_date <= max(rental.due_date, date.today()):
            raise HTTPException(409, "Запрошенная дата уже не подходит для продления")
        bookings = service_get("bookings", f"/bookings/?game_copy_id={rental.game_copy_id}")
        for booking in bookings:
            if (
                booking["id"] != rental.booking_id
                and booking["status"] == "confirmed"
                and date.fromisoformat(booking["start_date"]) < request.requested_date
                and date.fromisoformat(booking["end_date"]) > rental.due_date
            ):
                raise HTTPException(409, "Продление пересекается с бронированием экземпляра")
        rental.due_date = request.requested_date

    request.status = "approved" if data.approved else "rejected"
    request.reviewed_at = utc_now()
    return save(session, request)
