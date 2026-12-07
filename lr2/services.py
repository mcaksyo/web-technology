import os
from decimal import Decimal

import httpx
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

PORTS = {"users": 8101, "catalog": 8102, "bookings": 8103, "rentals": 8104, "payments": 8105}


def service_url(service: str) -> str:
    return os.getenv(f"LAB2_{service.upper()}_URL", f"http://127.0.0.1:{PORTS[service]}").rstrip("/")


def service_public_url(service: str) -> str:
    return os.getenv(f"LAB2_{service.upper()}_PUBLIC_URL", service_url(service)).rstrip("/")


def service_request(service: str, method: str, path: str, *, params=None, data=None):
    try:
        return httpx.request(method, f"{service_url(service)}{path}", params=params, json=data, timeout=3)
    except httpx.RequestError as error:
        raise HTTPException(503, f"Сервис {service} недоступен") from error


def service_get(service: str, path: str):
    response = service_request(service, "GET", path)
    if response.status_code == 404:
        raise HTTPException(404, f"Запись {path} не найдена в сервисе {service}")
    if not response.is_success:
        raise HTTPException(502, f"Сервис {service} вернул ошибку")
    return response.json()


def find(session, model, row_id):
    row = session.get(model, row_id)
    if row is None:
        raise HTTPException(404, "Запись не найдена")
    return row


def save(session, row):
    session.add(row)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, "Запись нарушает ограничение базы данных") from error
    session.refresh(row)
    return row


def money(value):
    return Decimal(value).quantize(Decimal("0.01"))
