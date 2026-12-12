from datetime import UTC

from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Repository, Transaction
from app.modules.common import utc_now
from app.modules.consents.schemas import ConsentPurpose
from app.modules.consents.service import require_consent
from app.modules.homes.service import owned_home
from app.modules.location.repository import locations_for, locations_path, remove_location
from app.modules.location.schemas import LocationInput

MAX_LOCATED_HOMES = 50


class LocationService:
    def __init__(self, repository: Repository, uid: str, home_id: str, notice_version: str) -> None:
        self.repository = repository
        self.uid = uid
        self.home_id = home_id
        self.notice_version = notice_version

    async def _authorize(self, transaction: Transaction) -> None:
        await owned_home(transaction, self.uid, self.home_id)
        await require_consent(transaction, self.uid, ConsentPurpose.LOCATION, self.notice_version)

    async def get(self) -> Document:
        async def read(transaction: Transaction) -> Document:
            await self._authorize(transaction)
            locations = await locations_for(transaction, self.uid)
            location = locations.get(self.home_id)
            if location is None:
                raise api_error(404, "location_not_found")
            return location

        return await self.repository.atomic(read)

    async def put(self, body: LocationInput) -> Document:
        async def put(transaction: Transaction) -> Document:
            await self._authorize(transaction)
            locations = await locations_for(transaction, self.uid)
            if self.home_id not in locations and len(locations) >= MAX_LOCATED_HOMES:
                raise api_error(409, "location_limit_reached")
            location = dict(
                **body.model_dump(exclude={"captured_at"}),
                district_code=None, district_status="pending",
                captured_at=body.captured_at.astimezone(UTC) if body.captured_at else utc_now(),
            )
            locations[self.home_id] = location
            transaction.set(locations_path(self.uid), {"homes": locations})
            return location

        return await self.repository.atomic(put)

    async def delete(self) -> None:
        async def delete(transaction: Transaction) -> None:
            await owned_home(transaction, self.uid, self.home_id, include_archived=True)
            await remove_location(transaction, self.uid, self.home_id)

        await self.repository.atomic(delete)
