from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from app.infrastructure.firestore.client import FirestoreStatus

router = APIRouter(tags=["Sistema"])


class DependencyStatus(BaseModel):
    firestore: FirestoreStatus


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    dependencies: DependencyStatus


@router.get(
    "/ready",
    summary="Comprobar la disponibilidad de dependencias",
    responses={503: {"model": ReadinessResponse, "description": "Firestore no disponible"}},
)
async def ready(request: Request, response: Response) -> ReadinessResponse:
    firestore = await request.app.state.firebase.readiness()
    available = firestore != "unavailable"
    if not available:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    response.headers["Cache-Control"] = "no-store"
    return ReadinessResponse(
        status="ready" if available else "not_ready",
        dependencies=DependencyStatus(firestore=firestore),
    )
