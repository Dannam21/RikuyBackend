from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Reader, Repository, Transaction
from app.modules.common import Page, page, resource_id, utc_now
from app.modules.homes.schemas import Home, HomeInput, HomePatch
from app.modules.location.repository import remove_location


def home_path(home_id: str) -> str:
    return f"homes/{home_id}"


async def owned_home(
    reader: Reader, uid: str, home_id: str, *, include_archived: bool = False
) -> Document:
    home = await reader.get(home_path(home_id))
    if home is None or home["owner_uid"] != uid or (
        not include_archived and home["status"] != "active"
    ):
        raise api_error(404, "home_not_found")
    return home


class HomeService:
    def __init__(self, repository: Repository, uid: str) -> None:
        self.repository = repository
        self.uid = uid

    async def create(self, body: HomeInput) -> Document:
        home_id = resource_id()
        now = utc_now()
        home = dict(
            **body.model_dump(), id=home_id, owner_uid=self.uid, district_code=None,
            status="active", created_at=now, updated_at=now,
        )

        async def create(transaction: Transaction) -> Document:
            transaction.set(home_path(home_id), home)
            return home

        return await self.repository.atomic(create)

    async def list(self, limit: int, cursor: str | None) -> Page[Home]:
        rows = await self.repository.list(
            "homes", {"owner_uid": self.uid, "status": "active"}, limit + 1, cursor
        )
        return page(Home, rows, limit)

    async def get(self, home_id: str) -> Document:
        return await owned_home(self.repository, self.uid, home_id)

    async def update(self, home_id: str, body: HomePatch) -> Document:
        async def update(transaction: Transaction) -> Document:
            home = await owned_home(transaction, self.uid, home_id)
            home.update(body.model_dump(exclude_unset=True), updated_at=utc_now())
            transaction.set(home_path(home_id), home)
            return home

        return await self.repository.atomic(update)

    async def archive(self, home_id: str) -> None:
        async def archive(transaction: Transaction) -> None:
            home = await owned_home(transaction, self.uid, home_id, include_archived=True)
            await remove_location(transaction, self.uid, home_id)
            if home["status"] == "active":
                home.update(status="archived", updated_at=utc_now())
                transaction.set(home_path(home_id), home)

        await self.repository.atomic(archive)
