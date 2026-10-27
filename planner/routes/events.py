from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from database.connection import get_session
from models.events import Event, EventUpdate

event_router = APIRouter(tags=["Events"])
SessionDependency = Annotated[Session, Depends(get_session)]


@event_router.get("/", response_model=list[Event])
def retrieve_all_events(session: SessionDependency) -> list[Event]:
    return list(session.exec(select(Event)).all())


@event_router.get("/{event_id}", response_model=Event)
def retrieve_event(event_id: int, session: SessionDependency) -> Event:
    event = session.get(Event, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event with supplied ID does not exist.",
        )
    return event


@event_router.post("/new", status_code=status.HTTP_201_CREATED)
def create_event(new_event: Event, session: SessionDependency) -> dict:
    session.add(new_event)
    session.commit()
    session.refresh(new_event)
    return {"message": "Event created successfully."}


@event_router.put("/edit/{event_id}", response_model=Event)
def update_event(
    event_id: int,
    new_data: EventUpdate,
    session: SessionDependency,
) -> Event:
    event = session.get(Event, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event with supplied ID does not exist.",
        )

    for key, value in new_data.model_dump(exclude_unset=True).items():
        setattr(event, key, value)

    session.add(event)
    session.commit()
    session.refresh(event)
    return event


@event_router.delete("/delete/{event_id}")
def delete_event(event_id: int, session: SessionDependency) -> dict:
    event = session.get(Event, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event with supplied ID does not exist.",
        )

    session.delete(event)
    session.commit()
    return {"message": "Event deleted successfully."}


@event_router.delete("/")
def delete_all_events(session: SessionDependency) -> dict:
    events = list(session.exec(select(Event)).all())
    for event in events:
        session.delete(event)
    session.commit()
    return {"message": "Events deleted successfully."}
