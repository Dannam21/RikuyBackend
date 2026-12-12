from fastapi import APIRouter

from app.api.dependencies import Database
from app.core.security import CurrentIdentity
from app.infrastructure.firestore.repository import Document
from app.modules.common import Cursor, Limit, Page, ResourceId
from app.modules.rooms.schemas import Room, RoomInput, RoomPatch
from app.modules.rooms.service import RoomService

router = APIRouter(prefix="/homes/{home_id}/rooms", tags=["Ambientes"])


@router.post("", response_model=Room, status_code=201)
async def create_room(
    home_id: ResourceId, body: RoomInput, identity: CurrentIdentity, repository: Database
) -> Document:
    return await RoomService(repository, identity.uid, home_id).create(body)


@router.get("")
async def list_rooms(
    home_id: ResourceId, identity: CurrentIdentity, repository: Database,
    limit: Limit = 20, cursor: Cursor = None,
) -> Page[Room]:
    return await RoomService(repository, identity.uid, home_id).list(limit, cursor)


@router.get("/{room_id}", response_model=Room)
async def get_room(
    home_id: ResourceId, room_id: ResourceId, identity: CurrentIdentity, repository: Database
) -> Document:
    return await RoomService(repository, identity.uid, home_id).get(room_id)


@router.patch("/{room_id}", response_model=Room)
async def update_room(
    home_id: ResourceId, room_id: ResourceId, body: RoomPatch,
    identity: CurrentIdentity, repository: Database,
) -> Document:
    return await RoomService(repository, identity.uid, home_id).update(room_id, body)


@router.delete("/{room_id}", status_code=204, summary="Archivar ambiente")
async def archive_room(
    home_id: ResourceId, room_id: ResourceId, identity: CurrentIdentity, repository: Database
) -> None:
    await RoomService(repository, identity.uid, home_id).archive(room_id)
