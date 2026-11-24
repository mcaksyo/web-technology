from hashlib import scrypt
from secrets import token_bytes

from fastapi import APIRouter
from sqlmodel import select

from database import Database
from models import User, UserAccess, UserCreate, UserProfile, UserRead
from services import find, save

router = APIRouter(prefix="/users", tags=["Пользователи"])


@router.post("/", status_code=201, response_model=UserRead)
def register(data: UserCreate, session: Database):
    salt = token_bytes(16)
    digest = scrypt(data.password.encode(), salt=salt, n=16384, r=8, p=1)
    user = User(**data.model_dump(exclude={"password"}), password_hash=f"{salt.hex()}:{digest.hex()}")
    return save(session, user)


@router.get("/", response_model=list[UserRead])
def list_users(session: Database):
    return session.exec(select(User).order_by(User.id)).all()


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: int, session: Database):
    return find(session, User, user_id)


@router.put("/{user_id}", response_model=UserRead)
def update_profile(user_id: int, data: UserProfile, session: Database):
    return save(session, find(session, User, user_id).sqlmodel_update(data.model_dump()))


@router.patch("/{user_id}/access", response_model=UserRead)
def update_access(user_id: int, data: UserAccess, session: Database):
    return save(session, find(session, User, user_id).sqlmodel_update(data.model_dump()))
