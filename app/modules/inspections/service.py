from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Reader, Repository, Transaction
from app.modules.common import Page, page, resource_id, utc_now
from app.modules.consents.schemas import ConsentPurpose
from app.modules.consents.service import require_consent
from app.modules.homes.service import owned_home
from app.modules.inspections.schemas import Inspection, InspectionInput, InspectionMode, InspectionStatus
from app.modules.rooms.service import require_room

PURPOSE_BY_MODE = {
    InspectionMode.IMAGES: ConsentPurpose.IMAGES,
    InspectionMode.VIDEO: ConsentPurpose.VIDEO,
    InspectionMode.LIVE: ConsentPurpose.LIVE,
}
TRANSITIONS = {
    InspectionStatus.CREATED: {InspectionStatus.IN_PROGRESS, InspectionStatus.CANCELLED},
    InspectionStatus.IN_PROGRESS: {InspectionStatus.COMPLETED, InspectionStatus.CANCELLED, InspectionStatus.FAILED},
}


def inspection_path(inspection_id: str) -> str:
    return f"inspections/{inspection_id}"


class InspectionService:
    def __init__(self, repository: Repository, uid: str, notice_version: str) -> None:
        self.repository = repository
        self.uid = uid
        self.notice_version = notice_version

    async def _owned(self, reader: Reader, inspection_id: str) -> Document:
        inspection = await reader.get(inspection_path(inspection_id))
        if inspection is None or inspection["owner_uid"] != self.uid:
            raise api_error(404, "inspection_not_found")
        return inspection

    async def _authorize_processing(
        self, reader: Reader, home_id: str, room_id: str | None, mode: InspectionMode,
        *, grant_id: str | None = None,
    ) -> str:
        await owned_home(reader, self.uid, home_id)
        if room_id is not None:
            await require_room(reader, home_id, room_id)
        return await require_consent(
            reader, self.uid, PURPOSE_BY_MODE[mode], self.notice_version, grant_id=grant_id
        )

    async def require_processing(self, transaction: Transaction, inspection_id: str) -> None:
        """Guard for future workers before processing and inside a result-write transaction."""
        inspection = await self._owned(transaction, inspection_id)
        if inspection["status"] != InspectionStatus.IN_PROGRESS:
            raise api_error(409, "invalid_inspection_transition")
        await self._authorize_processing(
            transaction, inspection["home_id"], inspection["room_id"], inspection["mode"],
            grant_id=inspection["grant_id"],
        )

    async def create(self, body: InspectionInput) -> Document:
        inspection_id = resource_id()

        async def create(transaction: Transaction) -> Document:
            grant_id = await self._authorize_processing(transaction, body.home_id, body.room_id, body.mode)
            now = utc_now()
            inspection = dict(
                **body.model_dump(mode="json"), id=inspection_id, owner_uid=self.uid, grant_id=grant_id,
                status=InspectionStatus.CREATED.value, created_at=now, started_at=None, completed_at=None,
                updated_at=now, findings_count=0,
            )
            transaction.set(inspection_path(inspection_id), inspection)
            return inspection

        return await self.repository.atomic(create)

    async def get(self, inspection_id: str) -> Document:
        return await self._owned(self.repository, inspection_id)

    async def list(self, limit: int, cursor: str | None) -> Page[Inspection]:
        rows = await self.repository.list("inspections", {"owner_uid": self.uid}, limit + 1, cursor)
        return page(Inspection, rows, limit)

    async def start(self, inspection_id: str) -> Document:
        return await self._transition(inspection_id, InspectionStatus.IN_PROGRESS)

    async def cancel(self, inspection_id: str) -> Document:
        return await self._transition(inspection_id, InspectionStatus.CANCELLED)

    async def _transition(self, inspection_id: str, target: InspectionStatus) -> Document:
        async def transition(transaction: Transaction) -> Document:
            inspection = await self._owned(transaction, inspection_id)
            if target not in TRANSITIONS.get(inspection["status"], ()):
                raise api_error(409, "invalid_inspection_transition")
            if target == InspectionStatus.IN_PROGRESS:
                await self._authorize_processing(
                    transaction, inspection["home_id"], inspection["room_id"], inspection["mode"],
                    grant_id=inspection["grant_id"],
                )
            now = utc_now()
            inspection.update(status=target.value, updated_at=now)
            if target == InspectionStatus.IN_PROGRESS:
                inspection["started_at"] = now
            transaction.set(inspection_path(inspection_id), inspection)
            return inspection

        return await self.repository.atomic(transition)
