from fastapi import APIRouter, Request

from app.api.dependencies import AppSettings, Database
from app.core.security import CurrentIdentity
from app.modules.analysis.schemas import AnalysisResponse, AnalyzeInput, VerificationResponse, VerifyInput
from app.modules.analysis.service import AnalysisService
from app.modules.common import ResourceId

router = APIRouter(prefix="/inspections", tags=["Análisis con Gemini"])


@router.post("/{inspection_id}/analyze", response_model=AnalysisResponse, summary="Analizar una foto")
async def analyze_photo(
    inspection_id: ResourceId, body: AnalyzeInput, identity: CurrentIdentity, repository: Database,
    settings: AppSettings, request: Request,
) -> AnalysisResponse:
    service = AnalysisService(repository, identity.uid, settings, request.app.state.gemini)
    return await service.analyze(inspection_id, body)


@router.post("/{inspection_id}/verify", response_model=VerificationResponse, summary="Verificar una corrección")
async def verify_correction(
    inspection_id: ResourceId, body: VerifyInput, identity: CurrentIdentity, repository: Database,
    settings: AppSettings, request: Request,
) -> VerificationResponse:
    service = AnalysisService(repository, identity.uid, settings, request.app.state.gemini)
    return await service.verify(inspection_id, body)
