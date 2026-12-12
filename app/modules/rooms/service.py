from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Reader, Repository, Transaction
from app.modules.common import Page, page, resource_id, utc_now
from app.modules.homes.service import home_path, owned_home
from app.modules.rooms.schemas import Room, RoomInput, RoomPatch


def rooms_path(home_id: str) -> str:
    return f"{home_path(home_id)}/rooms"


async def require_room(
    reader: Reader, home_id: str, room_id: str, *, include_archived: bool = False
) -> Document:
    room = await reader.get(f"{rooms_path(home_id)}/{room_id}")
    if room is None or room["home_id"] != home_id or (
        not include_archived and room["status"] != "active"
    ):
        raise api_error(404, "room_not_found")
    return room


class RoomService:
    def __init__(self, repository: Repository, uid: str, home_id: str) -> None:
        self.repository = repository
        self.uid = uid
        self.home_id = home_id
        self.path = rooms_path(home_id)

    async def create(self, body: RoomInput) -> Document:
        room_id = resource_id()

        async def create(transaction: Transaction) -> Document:
            await owned_home(transaction, self.uid, self.home_id)
            now = utc_now()
            room = dict(
                **body.model_dump(), id=room_id, home_id=self.home_id,
                status="active", created_at=now, updated_at=now,
            )
            transaction.set(f"{self.path}/{room_id}", room)
            return room

        return await self.repository.atomic(create)

    async def list(self, limit: int, cursor: str | None) -> Page[Room]:
        async def read(transaction: Transaction) -> Page[Room]:
            await owned_home(transaction, self.uid, self.home_id)
            rows = await transaction.list(self.path, {"status": "active"}, limit + 1, cursor)
            return page(Room, rows, limit)

        return await self.repository.atomic(read)

    async def get(self, room_id: str) -> Document:
        async def read(transaction: Transaction) -> Document:
            await owned_home(transaction, self.uid, self.home_id)
            return await require_room(transaction, self.home_id, room_id)

        return await self.repository.atomic(read)

    async def update(self, room_id: str, body: RoomPatch) -> Document:
        async def update(transaction: Transaction) -> Document:
            await owned_home(transaction, self.uid, self.home_id)
            room = await require_room(transaction, self.home_id, room_id)
            room.update(body.model_dump(exclude_unset=True), updated_at=utc_now())
            transaction.set(f"{self.path}/{room_id}", room)
            return room

        return await self.repository.atomic(update)

    async def archive(self, room_id: str) -> None:
        async def archive(transaction: Transaction) -> None:
            await owned_home(transaction, self.uid, self.home_id)
            room = await require_room(transaction, self.home_id, room_id, include_archived=True)
            if room["status"] == "active":
                room.update(status="archived", updated_at=utc_now())
                transaction.set(f"{self.path}/{room_id}", room)

        await self.repository.atomic(archive)
