import re

from fastapi import APIRouter, Body, HTTPException, Request, Response

from services import service_request


router = APIRouter(prefix="/web-api", include_in_schema=False)

ROUTES = {
    "users": {
        "GET": r"users/(?:\d+)?",
        "POST": r"users/",
        "PUT": r"users/\d+",
        "PATCH": r"users/\d+/access",
    },
    "bookings": {
        "GET": r"bookings/(?:\d+|availability)?",
        "POST": r"bookings/",
        "PATCH": r"bookings/\d+/cancel",
    },
    "rentals": {
        "GET": r"(?:rentals/(?:\d+(?:/extensions)?)?|reviews/)",
        "POST": r"rentals/(?:from-booking/\d+|\d+/(?:extensions|review))",
        "PATCH": r"rentals/\d+/(?:return|extensions/\d+)",
    },
    "payments": {
        "GET": r"payments/(?:\d+(?:/refunds)?)?",
        "POST": r"payments/(?:from-booking/\d+|\d+/refunds)",
    },
}


@router.api_route("/{service}/{path:path}", methods=["GET", "POST", "PUT", "PATCH"])
def forward(service: str, path: str, request: Request, data: dict | None = Body(default=None)):
    pattern = ROUTES.get(service, {}).get(request.method)
    if pattern is None or re.fullmatch(pattern, path) is None:
        raise HTTPException(404, "Маршрут не найден")
    response = service_request(
        service, request.method, f"/{path}", params=request.query_params.multi_items(), data=data,
    )
    return Response(content=response.content, status_code=response.status_code, media_type="application/json")
