from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Reader, Repository, Transaction
from app.modules.common import resource_id, utc_now
from app.modules.consents.schemas import Consent, ConsentInput, ConsentList, ConsentPurpose
from app.modules.location.repository import locations_path


def consents_path(uid: str) -> str:
    return f"users/{uid}/consents"


async def require_consent(
    reader: Reader, uid: str, purpose: ConsentPurpose, notice_version: str, *, grant_id: str | None = None
) -> str:
    consent = await reader.get(f"{consents_path(uid)}/{purpose}")
    if consent is None or not consent["granted"] or consent["notice_version"] != notice_version:
        raise api_error(403, "consent_required")
    if grant_id is not None and consent["grant_id"] != grant_id:
        raise api_error(403, "consent_changed")
    return consent["grant_id"]


class ConsentService:
    def __init__(self, repository: Repository, uid: str, notice_version: str) -> None:
        self.repository = repository
        self.uid = uid
        self.notice_version = notice_version

    async def list(self) -> ConsentList:
        records = await self.repository.list(consents_path(self.uid), {}, len(ConsentPurpose), None)
        return ConsentList(
            current_notice_version=self.notice_version,
            items=[Consent.model_validate(record) for record in records],
        )

    async def put(self, purpose: ConsentPurpose, body: ConsentInput) -> Document:
        if body.granted and body.notice_version != self.notice_version:
            raise api_error(409, "notice_version_mismatch")
        path = f"{consents_path(self.uid)}/{purpose}"

        async def put(transaction: Transaction) -> Document:
            previous = await transaction.get(path)
            same_grant = previous and previous["granted"] and previous["notice_version"] == self.notice_version
            if body.granted and same_grant:
                return previous
            if purpose == ConsentPurpose.LOCATION:
                # Every revocation or new grant clears coordinates linked to prior grants.
                transaction.delete(locations_path(self.uid))
            if not body.granted and previous is not None and not previous["granted"]:
                return previous

            now = utc_now()
            if body.granted:
                consent = dict(
                    granted=True, notice_version=self.notice_version, grant_id=resource_id(),
                    granted_at=now, revoked_at=None,
                )
            else:
                consent = dict(
                    granted=False, notice_version=previous["notice_version"] if previous else self.notice_version,
                    grant_id=None, granted_at=previous["granted_at"] if previous else None, revoked_at=now,
                )
            consent.update(uid=self.uid, purpose=purpose.value)
            transaction.set(path, consent)
            return consent

        return await self.repository.atomic(put)
