from fastapi import FastAPI

from database import database_lifespan
from models import Booking, ExtensionRequest, Game, GameCopy, Payment, Refund, Rental, User
from routes import bookings, catalog, payments, rentals, users


def create_service(name, router, *models):
    app = FastAPI(title=f"Аренда настольных игр — {name}", lifespan=database_lifespan(name, models))
    app.include_router(router)
    return app


users_app = create_service("users", users.router, User)
catalog_app = create_service("catalog", catalog.router, Game, GameCopy)
bookings_app = create_service("bookings", bookings.router, Booking)
rentals_app = create_service("rentals", rentals.router, Rental, ExtensionRequest)
payments_app = create_service("payments", payments.router, Payment, Refund)
