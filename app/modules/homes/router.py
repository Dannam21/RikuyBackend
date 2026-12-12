from fastapi import APIRouter

from app.api.dependencies import Database
from app.core.security import CurrentIdentity
from app.infrastructure.firestore.repository import Document
from app.modules.common import Cursor, Limit, Page, ResourceId
from app.modules.homes.schemas import Home, HomeInput, HomePatch
from app.modules.homes.service import HomeService

router = APIRouter(prefix="/homes", tags=["Viviendas"])


@router.post("", response_model=Home, status_code=201)
async def create_home(body: HomeInput, identity: CurrentIdentity, repository: Database) -> Document:
    return await HomeService(repository, identity.uid).create(body)


@router.get("")
async def list_homes(
    identity: CurrentIdentity, repository: Database, limit: Limit = 20, cursor: Cursor = None
) -> Page[Home]:
    return await HomeService(repository, identity.uid).list(limit, cursor)


@router.get("/{home_id}", response_model=Home)
async def get_home(home_id: ResourceId, identity: CurrentIdentity, repository: Database) -> Document:
    return await HomeService(repository, identity.uid).get(home_id)


@router.patch("/{home_id}", response_model=Home)
async def update_home(
    home_id: ResourceId, body: HomePatch, identity: CurrentIdentity, repository: Database
) -> Document:
    return await HomeService(repository, identity.uid).update(home_id, body)


@router.delete("/{home_id}", status_code=204, summary="Archivar vivienda y eliminar su ubicación")
async def archive_home(home_id: ResourceId, identity: CurrentIdentity, repository: Database) -> None:
    await HomeService(repository, identity.uid).archive(home_id)
