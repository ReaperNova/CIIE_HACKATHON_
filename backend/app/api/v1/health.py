from fastapi import APIRouter, Response, status

from app.api.deps import DB
from app.schemas.health import HealthResponse
from app.services.health import database_is_available

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
def health(response: Response, db: DB) -> HealthResponse:
    if database_is_available(db):
        return HealthResponse(status="ok", database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="degraded", database="unavailable")
