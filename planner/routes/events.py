from beanie import PydanticObjectId
from fastapi import APIRouter, HTTPException, status

from models.events import Event, EventUpdate

event_router = APIRouter(tags=["Events"])


@event_router.get("/", response_model=list[Event])
async def retrieve_all_events() -> list[Event]:
    return await Event.find_all().to_list()


@event_router.get("/{event_id}", response_model=Event)
async def retrieve_event(event_id: PydanticObjectId) -> Event:
    event = await Event.get(event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event with supplied ID does not exist.",
        )
    return event


@event_router.post("/new", status_code=status.HTTP_201_CREATED)
async def create_event(body: Event) -> dict:
    await body.insert()
    return {"message": "Event created successfully."}


@event_router.put("/{event_id}", response_model=Event)
async def update_event(event_id: PydanticObjectId, body: EventUpdate) -> Event:
    event = await Event.get(event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event with supplied ID does not exist.",
        )

    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if changes:
        await event.set(changes)
    return event


@event_router.delete("/{event_id}")
async def delete_event(event_id: PydanticObjectId) -> dict:
    event = await Event.get(event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event with supplied ID does not exist.",
        )

    await event.delete()
    return {"message": "Event deleted successfully."}
