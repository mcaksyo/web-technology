from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from models.events import Event
from models.users import User

DATABASE_URL = "sqlite:///planner.db"
engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


def conn() -> None:
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
