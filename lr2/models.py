from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field as InputField, model_validator
from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UserProfile(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=255, unique=True)
    phone: str | None = Field(default=None, max_length=20)


class UserCreate(UserProfile):
    password: str = Field(min_length=8, max_length=128)


class UserRead(UserProfile):
    id: int
    role: str
    status: str
    created_at: datetime


class UserAccess(BaseModel):
    role: Literal["customer", "staff", "admin"]
    status: Literal["active", "blocked"]


class User(UserProfile, table=True):
    __tablename__ = "users"
    id: int | None = Field(default=None, primary_key=True)
    password_hash: str = Field(max_length=255)
    role: str = Field(default="customer", max_length=20)
    status: str = Field(default="active", max_length=20)
    created_at: datetime = Field(default_factory=utc_now)


class GameFields(SQLModel):
    name: str = Field(min_length=1, max_length=255)
    description: str
    genre: str = Field(min_length=1, max_length=100)
    min_players: int = Field(ge=1)
    max_players: int = Field(ge=1)
    min_age: int = Field(ge=0)
    rental_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    image_url: str | None = Field(default=None, max_length=500)
    status: Literal["active", "archived"] = "active"

    @model_validator(mode="after")
    def validate_players(self):
        if self.max_players < self.min_players:
            raise ValueError("Максимум игроков меньше минимума")
        return self


class GameCreate(GameFields):
    copy_count: int = Field(default=0, ge=0)


class Game(GameFields, table=True):
    __tablename__ = "games"
    __table_args__ = (CheckConstraint("min_players <= max_players"),)
    id: int | None = Field(default=None, primary_key=True)
    status: str = Field(default="active", max_length=30)


class CopyCount(BaseModel):
    count: int = InputField(ge=0)


class GameCopyRead(SQLModel):
    id: int
    game_id: int
    inventory_number: str
    status: str
    created_at: datetime


class GameCopy(SQLModel, table=True):
    __tablename__ = "game_copies"
    id: int | None = Field(default=None, primary_key=True)
    inventory_number: str = Field(min_length=1, max_length=50, unique=True)
    # Existing SQLite files require this column. The catalog API does not expose it.
    condition: str = Field(default="—", max_length=50)
    status: str = Field(default="available", max_length=30)
    game_id: int = Field(foreign_key="games.id", index=True)
    created_at: datetime = Field(default_factory=utc_now)


class BookingInput(SQLModel):
    user_id: int = Field(gt=0)
    game_copy_id: int = Field(gt=0)
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date >= self.end_date:
            raise ValueError("Дата окончания должна быть позже даты начала")
        return self


class Booking(BookingInput, table=True):
    __tablename__ = "bookings"
    __table_args__ = (CheckConstraint("start_date < end_date"),)
    id: int | None = Field(default=None, primary_key=True)
    status: str = Field(default="confirmed", max_length=30)
    total_price: Decimal = Field(max_digits=10, decimal_places=2)
    created_at: datetime = Field(default_factory=utc_now)


class Rental(SQLModel, table=True):
    __tablename__ = "rentals"
    id: int | None = Field(default=None, primary_key=True)
    booking_id: int = Field(unique=True)
    user_id: int
    game_copy_id: int
    issue_date: date
    due_date: date
    return_date: date | None = None
    return_condition: str | None = Field(default=None, max_length=50)
    status: str = Field(default="issued", max_length=30)


class ExtensionRequest(SQLModel, table=True):
    __tablename__ = "extension_requests"
    id: int | None = Field(default=None, primary_key=True)
    rental_id: int = Field(foreign_key="rentals.id", index=True)
    requested_date: date
    status: str = Field(default="pending", max_length=30)
    created_at: datetime = Field(default_factory=utc_now)
    reviewed_at: datetime | None = None


class ReviewInput(BaseModel):
    user_id: int = InputField(gt=0)
    rating: int = InputField(ge=1, le=5)
    comment: str = InputField(min_length=1, max_length=1000)


class Review(SQLModel, table=True):
    __tablename__ = "reviews"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5"),)
    id: int | None = Field(default=None, primary_key=True)
    rental_id: int = Field(foreign_key="rentals.id", unique=True)
    user_id: int
    game_id: int = Field(index=True)
    rating: int
    comment: str = Field(max_length=1000)
    created_at: datetime = Field(default_factory=utc_now)


class Payment(SQLModel, table=True):
    __tablename__ = "payments"
    id: int | None = Field(default=None, primary_key=True)
    booking_id: int = Field(unique=True)
    user_id: int = Field(index=True)
    amount: Decimal = Field(max_digits=10, decimal_places=2)
    currency: str = Field(default="RUB", max_length=3)
    payment_method: str = Field(max_length=50)
    transaction_id: str = Field(max_length=255, unique=True)
    status: str = Field(default="paid", max_length=30)
    created_at: datetime = Field(default_factory=utc_now)
    paid_at: datetime = Field(default_factory=utc_now)


class Refund(SQLModel, table=True):
    __tablename__ = "refunds"
    __table_args__ = (UniqueConstraint("payment_id", "transaction_id"),)
    id: int | None = Field(default=None, primary_key=True)
    payment_id: int = Field(foreign_key="payments.id", index=True)
    amount: Decimal = Field(max_digits=10, decimal_places=2)
    reason: str
    transaction_id: str = Field(max_length=255)
    status: str = Field(default="completed", max_length=30)
    created_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime = Field(default_factory=utc_now)


class ReturnInput(BaseModel):
    condition: str = InputField(min_length=1, max_length=50)


class ExtensionInput(BaseModel):
    requested_date: date


class ExtensionDecision(BaseModel):
    approved: bool


class PaymentInput(BaseModel):
    payment_method: str = InputField(min_length=1, max_length=50)


class RefundInput(BaseModel):
    amount: Decimal = InputField(gt=0, max_digits=10, decimal_places=2)
    reason: str = InputField(min_length=1, max_length=500)
