import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import event
from sqlalchemy.engine import URL
from sqlmodel import SQLModel, Session, create_engine


def data_directory():
    return Path(os.getenv("LAB2_DATA_DIR", Path(__file__).parent / "data"))


def database_lifespan(service, models):
    @asynccontextmanager
    async def lifespan(app):
        directory = data_directory()
        directory.mkdir(parents=True, exist_ok=True)
        engine = create_engine(
            URL.create("sqlite", database=str(directory / f"{service}.db")),
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys = ON")

        try:
            SQLModel.metadata.create_all(engine, tables=[model.__table__ for model in models])
            app.state.engine = engine
            yield
        finally:
            engine.dispose()

    return lifespan


def get_session(request: Request):
    with Session(request.app.state.engine) as session:
        yield session


Database = Annotated[Session, Depends(get_session)]
