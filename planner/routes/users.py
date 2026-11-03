from fastapi import APIRouter, HTTPException, status

from models.users import User, UserSignIn

user_router = APIRouter(tags=["User"])


@user_router.post("/signup", status_code=status.HTTP_201_CREATED)
async def sign_user_up(user: User) -> dict:
    user_exists = await User.find_one(User.email == user.email)
    if user_exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with email provided already exists.",
        )

    await user.insert()
    return {"message": "User successfully registered."}


@user_router.post("/signin")
async def sign_user_in(user: UserSignIn) -> dict:
    user_exists = await User.find_one(User.email == user.email)
    if user_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User with email does not exist.",
        )

    if user_exists.password != user.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid details passed.",
        )

    return {"message": "User signed in successfully."}
