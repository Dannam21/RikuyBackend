from fastapi import APIRouter, Request

from app.api.dependencies import AppSettings, Database
from app.core.security import CurrentIdentity
from app.modules.live.service import LiveService, LiveSession, LiveSessionInput

router = APIRouter(prefix="/live", tags=["Gemini Live"])


@router.post("/session", response_model=LiveSession, summary="Crear token efímero para Gemini Live")
async def create_live_session(
    body: LiveSessionInput, identity: CurrentIdentity, repository: Database, settings: AppSettings,
    request: Request,
) -> LiveSession:
    return await LiveService(repository, identity.uid, settings, request.app.state.gemini).create(body)
