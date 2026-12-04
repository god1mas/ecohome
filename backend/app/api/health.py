from fastapi import APIRouter, Request

from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Report API availability and broker connection status separately."""
    return HealthResponse(mqtt=request.app.state.mqtt.status)
