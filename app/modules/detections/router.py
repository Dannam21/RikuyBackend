from fastapi import APIRouter

from app.api.dependencies import AppSettings, Database
from app.core.security import CurrentIdentity
from app.modules.common import Cursor, Limit, Page, ResourceId
from app.modules.detections.schemas import Detection, InspectionSummary
from app.modules.detections.service import DetectionService

router = APIRouter(prefix="/inspections/{inspection_id}", tags=["Detecciones"])


@router.get("/detections")
async def list_detections(
    inspection_id: ResourceId, identity: CurrentIdentity, repository: Database, settings: AppSettings,
    limit: Limit = 20, cursor: Cursor = None,
) -> Page[Detection]:
    return await DetectionService(repository, identity.uid, settings.privacy_notice_version).list(
        inspection_id, limit, cursor
    )


@router.get("/detections/{detection_id}")
async def get_detection(
    inspection_id: ResourceId, detection_id: ResourceId, identity: CurrentIdentity,
    repository: Database, settings: AppSettings,
) -> Detection:
    return await DetectionService(repository, identity.uid, settings.privacy_notice_version).get(
        inspection_id, detection_id
    )


@router.get("/summary")
async def get_summary(
    inspection_id: ResourceId, identity: CurrentIdentity, repository: Database, settings: AppSettings,
) -> InspectionSummary:
    return await DetectionService(repository, identity.uid, settings.privacy_notice_version).summary(inspection_id)
