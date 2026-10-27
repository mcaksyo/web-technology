from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from database.connection import conn
from routes.events import event_router
from routes.users import user_router

app = FastAPI(title="Planner API — SQLModel")

app.include_router(user_router, prefix="/user")
app.include_router(event_router, prefix="/event")


@app.on_event("startup")
def on_startup() -> None:
    conn()


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse(url="/event/", status_code=303)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)
