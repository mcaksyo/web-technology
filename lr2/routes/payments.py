from uuid import uuid4

from fastapi import APIRouter, HTTPException
from sqlmodel import select, text

from database import Database
from models import Payment, PaymentInput, Refund, RefundInput
from services import find, money, save, service_get

router = APIRouter(prefix="/payments", tags=["Платежи"])


@router.post("/from-booking/{booking_id}", status_code=201, response_model=Payment)
def record_payment(booking_id: int, data: PaymentInput, session: Database):
    booking = service_get("bookings", f"/bookings/{booking_id}")
    if booking["status"] != "confirmed":
        raise HTTPException(409, "К оплате принимается подтверждённое бронирование")
    return save(session, Payment(
        booking_id=booking_id,
        user_id=booking["user_id"],
        amount=money(booking["total_price"]),
        payment_method=data.payment_method,
        transaction_id=f"demo-{uuid4()}",
    ))


@router.get("/", response_model=list[Payment])
def list_payments(session: Database, user_id: int | None = None, booking_id: int | None = None):
    query = select(Payment).order_by(Payment.id)
    if user_id is not None:
        query = query.where(Payment.user_id == user_id)
    if booking_id is not None:
        query = query.where(Payment.booking_id == booking_id)
    return session.exec(query).all()


@router.get("/{payment_id}", response_model=Payment)
def get_payment(payment_id: int, session: Database):
    return find(session, Payment, payment_id)


@router.get("/{payment_id}/refunds", response_model=list[Refund])
def list_refunds(payment_id: int, session: Database):
    find(session, Payment, payment_id)
    query = select(Refund).where(Refund.payment_id == payment_id).order_by(Refund.id)
    return session.exec(query).all()


@router.post("/{payment_id}/refunds", status_code=201, response_model=Refund)
def record_refund(payment_id: int, data: RefundInput, session: Database):
    session.exec(text("BEGIN IMMEDIATE"))
    payment = find(session, Payment, payment_id)
    amounts = select(Refund.amount).where(Refund.payment_id == payment_id)
    refunded = sum(session.exec(amounts))
    remaining = payment.amount - refunded
    if data.amount > remaining:
        raise HTTPException(409, "Сумма возврата превышает остаток")
    payment.status = "refunded" if data.amount == remaining else "partially_refunded"
    return save(session, Refund(
        payment_id=payment_id, amount=data.amount, reason=data.reason, transaction_id=f"demo-{uuid4()}"
    ))
