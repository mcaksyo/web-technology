from beanie import Document
from pydantic import BaseModel, ConfigDict, EmailStr


class User(Document):
    email: EmailStr
    password: str
    username: str

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "email": "vladlen.yanybin@uunet.ru",
                    "password": "Strong!123",
                    "username": "Яныбин Владлен ИВТ-ПО-401Б",
                }
            ]
        }
    )

    class Settings:
        name = "users"


class UserSignIn(BaseModel):
    email: EmailStr
    password: str
