from fastapi import APIRouter

from app.api.dependencies import AppSettings, Database
from app.core.security import CurrentIdentity
from app.infrastructure.firestore.repository import Document
from app.modules.common import ResourceId
from app.modules.location.schemas import Location, LocationInput
from app.modules.location.service import LocationService

router = APIRouter(prefix="/homes/{home_id}/location", tags=["Ubicación"])


@router.put("", response_model=Location)
async def put_location(
    home_id: ResourceId, body: LocationInput, identity: CurrentIdentity,
    repository: Database, settings: AppSettings,
) -> Document:
    return await LocationService(repository, identity.uid, home_id, settings.privacy_notice_version).put(body)


@router.get("", response_model=Location)
async def get_location(
    home_id: ResourceId, identity: CurrentIdentity, repository: Database, settings: AppSettings
) -> Document:
    return await LocationService(repository, identity.uid, home_id, settings.privacy_notice_version).get()


@router.delete("", status_code=204)
async def delete_location(
    home_id: ResourceId, identity: CurrentIdentity, repository: Database, settings: AppSettings
) -> None:
    await LocationService(repository, identity.uid, home_id, settings.privacy_notice_version).delete()
