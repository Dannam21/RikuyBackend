from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings
from app.core.errors import api_error
from app.core.firebase import FirebaseInitializationError
from app.core.security import CurrentIdentity
from app.infrastructure.firestore.repository import FirestoreRepository, Repository


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_repository(request: Request, identity: CurrentIdentity) -> Repository:
    try:
        client = request.app.state.firebase.get_firestore_client()
    except FirebaseInitializationError:
        raise api_error(503, "firestore_unavailable") from None
    return FirestoreRepository(client, get_settings(request).firestore_timeout_seconds)


Database = Annotated[Repository, Depends(get_repository)]
AppSettings = Annotated[Settings, Depends(get_settings)]
