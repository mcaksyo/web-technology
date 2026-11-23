from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from catalog.repository import GameRepository
from catalog.routes import UI_DIRECTORY, api_router as catalog_api
from catalog.routes import ui_router as catalog_ui
from database.connection import open_database, settings
from routes.events import event_router
from routes.users import user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with open_database(settings) as database:
        app.state.games = GameRepository(database)
        yield


app = FastAPI(title="Planner API — MongoDB", lifespan=lifespan)
app.include_router(user_router, prefix="/user")
app.include_router(event_router, prefix="/event")
app.include_router(catalog_api)
app.include_router(catalog_ui)
app.mount("/catalog/assets", StaticFiles(directory=UI_DIRECTORY / "assets"), name="catalog-assets")


@app.get("/", include_in_schema=False)
async def home() -> RedirectResponse:
    return RedirectResponse(url="/event/", status_code=303)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)
