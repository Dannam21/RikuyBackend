from fastapi import APIRouter

from app.api.dependencies import AppSettings, Database
from app.core.security import CurrentIdentity
from app.infrastructure.firestore.repository import Document
from app.modules.consents.schemas import Consent, ConsentInput, ConsentList, ConsentPurpose
from app.modules.consents.service import ConsentService

router = APIRouter(prefix="/users/me/consents", tags=["Consentimientos"])


@router.get("")
async def list_consents(identity: CurrentIdentity, repository: Database, settings: AppSettings) -> ConsentList:
    return await ConsentService(repository, identity.uid, settings.privacy_notice_version).list()


@router.put("/{purpose}", response_model=Consent)
async def update_consent(
    purpose: ConsentPurpose, body: ConsentInput, identity: CurrentIdentity,
    repository: Database, settings: AppSettings,
) -> Document:
    return await ConsentService(repository, identity.uid, settings.privacy_notice_version).put(purpose, body)
