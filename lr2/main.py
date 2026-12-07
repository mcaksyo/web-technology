from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from database import database_lifespan
from models import Booking, ExtensionRequest, Game, GameCopy, Payment, Refund, Rental, Review, User
from routes import bookings, catalog, payments, rentals, users
from services import PORTS, service_get, service_public_url
from ui_routes import router as browser_api
from usability import router as usability_api


def create_service(name, router, *models):
    app = FastAPI(title=f"Аренда настольных игр — {name}", lifespan=database_lifespan(name, models))
    app.include_router(router)
    return app


users_app = create_service("users", users.router, User)
catalog_app = create_service("catalog", catalog.router, Game, GameCopy)
bookings_app = create_service("bookings", bookings.router, Booking)
rentals_app = create_service("rentals", rentals.router, Rental, ExtensionRequest, Review)
rentals_app.include_router(rentals.reviews_router)
payments_app = create_service("payments", payments.router, Payment, Refund)
catalog_app.include_router(browser_api)
catalog_app.include_router(usability_api)


@catalog_app.get("/", include_in_schema=False)
def open_interface():
    return RedirectResponse("/ui/")


@catalog_app.get("/overview/{section}", include_in_schema=False)
def overview(section: str):
    if section not in {"users", "bookings", "rentals", "payments"}:
        raise HTTPException(404, "Раздел не найден")
    return service_get(section, f"/{section}/")


@catalog_app.get("/overview/docs/{section}", include_in_schema=False)
def open_service_docs(section: str):
    if section not in PORTS:
        raise HTTPException(404, "Раздел не найден")
    return RedirectResponse(f"{service_public_url(section)}/docs")


@catalog_app.get("/overview/rentals/{rental_id}/extensions", include_in_schema=False)
def overview_extensions(rental_id: int):
    return service_get("rentals", f"/rentals/{rental_id}/extensions")


@catalog_app.get("/overview/payments/{payment_id}/refunds", include_in_schema=False)
def overview_refunds(payment_id: int):
    return service_get("payments", f"/payments/{payment_id}/refunds")


catalog_app.mount("/ui", StaticFiles(directory=Path(__file__).parent / "ui", html=True), name="ui")
