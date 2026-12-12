from fastapi import APIRouter

from app.api.dependencies import Database
from app.core.security import CurrentIdentity
from app.infrastructure.firestore.repository import Document
from app.modules.users.schemas import ProfileInput, UserProfile
from app.modules.users.service import UserService

router = APIRouter(prefix="/users/me", tags=["Usuarios"])


@router.get("", response_model=UserProfile)
async def get_profile(identity: CurrentIdentity, repository: Database) -> Document:
    return await UserService(repository, identity.uid).get()


@router.post("/profile", response_model=UserProfile)
async def create_profile(body: ProfileInput, identity: CurrentIdentity, repository: Database) -> Document:
    return await UserService(repository, identity.uid).create(body)


@router.patch("/profile", response_model=UserProfile)
async def update_profile(body: ProfileInput, identity: CurrentIdentity, repository: Database) -> Document:
    return await UserService(repository, identity.uid).update(body)
