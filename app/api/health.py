from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter(tags=["Sistema"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: Literal["rikuy-backend"]
    version: str


@router.get("/health", summary="Comprobar el estado del proceso")
async def health(request: Request) -> HealthResponse:
    return HealthResponse(status="ok", service="rikuy-backend", version=request.app.version)
