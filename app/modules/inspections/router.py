from fastapi import APIRouter

from app.api.dependencies import AppSettings, Database
from app.core.security import CurrentIdentity
from app.infrastructure.firestore.repository import Document
from app.modules.common import Cursor, Limit, Page, ResourceId
from app.modules.inspections.schemas import CompleteInput, Inspection, InspectionAction, InspectionInput
from app.modules.inspections.service import InspectionService

router = APIRouter(prefix="/inspections", tags=["Inspecciones"])


@router.post("", response_model=Inspection, status_code=201)
async def create_inspection(
    body: InspectionInput, identity: CurrentIdentity, repository: Database, settings: AppSettings
) -> Document:
    return await InspectionService(repository, identity.uid, settings.privacy_notice_version).create(body)


@router.get("")
async def list_inspections(
    identity: CurrentIdentity, repository: Database, settings: AppSettings,
    limit: Limit = 20, cursor: Cursor = None,
) -> Page[Inspection]:
    return await InspectionService(repository, identity.uid, settings.privacy_notice_version).list(limit, cursor)


@router.get("/{inspection_id}", response_model=Inspection)
async def get_inspection(
    inspection_id: ResourceId, identity: CurrentIdentity, repository: Database, settings: AppSettings
) -> Document:
    return await InspectionService(repository, identity.uid, settings.privacy_notice_version).get(inspection_id)


@router.post("/{inspection_id}/start", response_model=Inspection)
async def start_inspection(
    inspection_id: ResourceId, identity: CurrentIdentity, repository: Database, settings: AppSettings,
    body: InspectionAction | None = None,
) -> Document:
    return await InspectionService(repository, identity.uid, settings.privacy_notice_version).start(inspection_id)


@router.post("/{inspection_id}/cancel", response_model=Inspection)
async def cancel_inspection(
    inspection_id: ResourceId, identity: CurrentIdentity, repository: Database, settings: AppSettings,
    body: InspectionAction | None = None,
) -> Document:
    return await InspectionService(repository, identity.uid, settings.privacy_notice_version).cancel(inspection_id)


@router.post("/{inspection_id}/complete", response_model=Inspection)
async def complete_inspection(
    inspection_id: ResourceId, identity: CurrentIdentity, repository: Database, settings: AppSettings,
    body: CompleteInput | None = None,
) -> Document:
    service = InspectionService(repository, identity.uid, settings.privacy_notice_version)
    return await service.complete(inspection_id, body or CompleteInput())
