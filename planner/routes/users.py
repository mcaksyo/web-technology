from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from database.connection import get_session
from models.users import User, UserSignIn

user_router = APIRouter(tags=["User"])
SessionDependency = Annotated[Session, Depends(get_session)]


@user_router.post("/signup", status_code=status.HTTP_201_CREATED)
def sign_new_user(data: User, session: SessionDependency) -> dict:
    existing_user = session.exec(
        select(User).where(User.email == data.email)
    ).first()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with supplied email already exists.",
        )

    session.add(data)
    session.commit()
    return {"message": "User successfully registered!"}


@user_router.post("/signin")
def sign_user_in(user: UserSignIn, session: SessionDependency) -> dict:
    registered_user = session.exec(
        select(User).where(User.email == user.email)
    ).first()
    if registered_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User does not exist.",
        )

    if registered_user.password != user.password:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Wrong credentials passed.",
        )

    return {"message": "User signed in successfully."}
