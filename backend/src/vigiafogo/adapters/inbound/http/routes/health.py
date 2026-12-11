from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from vigiafogo.adapters.inbound.http.dependencies import get_check_health
from vigiafogo.application.use_cases.check_health import CheckHealth

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse, "description": "Banco indisponível"}},
)
def health(
    response: Response,
    check_health: Annotated[CheckHealth, Depends(get_check_health)],
) -> HealthResponse:
    result = check_health.execute()
    if not result.ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if result.ok else "degraded",
        database="ok" if result.database_ok else "unavailable",
    )
