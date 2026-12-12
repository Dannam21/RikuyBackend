from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Repository, Transaction
from app.modules.common import utc_now
from app.modules.users.schemas import ProfileInput


class UserService:
    def __init__(self, repository: Repository, uid: str) -> None:
        self.repository = repository
        self.uid = uid
        self.path = f"users/{uid}"

    async def get(self) -> Document:
        profile = await self.repository.get(self.path)
        if profile is None:
            raise api_error(404, "profile_not_found")
        return profile

    async def create(self, body: ProfileInput) -> Document:
        async def create(transaction: Transaction) -> Document:
            profile = await transaction.get(self.path)
            if profile is not None:
                return profile
            now = utc_now()
            profile = dict(
                uid=self.uid, display_name=body.display_name, role="resident",
                status="active", created_at=now, updated_at=now,
            )
            transaction.set(self.path, profile)
            return profile

        return await self.repository.atomic(create)

    async def update(self, body: ProfileInput) -> Document:
        async def update(transaction: Transaction) -> Document:
            profile = await transaction.get(self.path)
            if profile is None:
                raise api_error(404, "profile_not_found")
            profile.update(display_name=body.display_name, updated_at=utc_now())
            transaction.set(self.path, profile)
            return profile

        return await self.repository.atomic(update)
