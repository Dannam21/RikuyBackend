import asyncio
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Callable, TYPE_CHECKING
from uuid import uuid4

from starlette.concurrency import run_in_threadpool

from app.core.config import ENV_FILE, Settings
from app.infrastructure.firestore.client import (
    FirestoreReadiness,
    FirestoreStatus,
    close_firestore_client,
)

if TYPE_CHECKING:
    from firebase_admin import App
    from google.cloud.firestore_v1 import AsyncClient

logger = logging.getLogger(__name__)
_emulator_environment_lock = Lock()
EMULATOR_VARIABLE = "FIRESTORE_EMULATOR_HOST"
AUTH_EMULATOR_VARIABLE = "FIREBASE_AUTH_EMULATOR_HOST"
WORKSPACE_ROOT = ENV_FILE.parent.parent


class FirebaseInitializationError(RuntimeError):
    """Firebase no pudo inicializarse con la configuración seleccionada."""


@dataclass(frozen=True)
class FirebaseResources:
    app: "App"
    client: "AsyncClient"
    delete_app: "Callable[[App], None]"


def _external_credential_file(path: str) -> Path:
    configured_path = Path(path)
    if not configured_path.is_absolute():
        raise FirebaseInitializationError("La ruta de credenciales debe ser absoluta y externa")
    resolved_path = configured_path.resolve(strict=True)
    if not resolved_path.is_file() or resolved_path.is_relative_to(WORKSPACE_ROOT):
        raise FirebaseInitializationError("La ruta de credenciales debe ser absoluta y externa")
    return resolved_path


def _open_firebase(settings: Settings, name: str) -> FirebaseResources:
    emulator_host = settings.firestore_emulator_host
    adc_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if settings.app_env == "production" and adc_path is not None:
        raise FirebaseInitializationError("Producción requiere ADC con identidad de servicio")
    credential_path = None
    if settings.firebase_credentials_path is not None:
        credential_path = _external_credential_file(settings.firebase_credentials_path.get_secret_value())
    elif not emulator_host and adc_path is not None:
        _external_credential_file(adc_path)

    import firebase_admin
    from firebase_admin import credentials, firestore_async
    from google.auth.credentials import AnonymousCredentials

    credential = None  # ADC para la conexión remota
    if emulator_host:
        credential = AnonymousCredentials()
    elif credential_path:
        credential = credentials.Certificate(str(credential_path))

    app = firebase_admin.initialize_app(
        credential,
        {"projectId": settings.firebase_project_id, "httpTimeout": settings.firebase_auth_timeout_seconds},
        name=name,
    )
    try:
        # El SDK captura el host durante la construcción del cliente.
        with _emulator_environment_lock:
            previous_host = os.environ.get(EMULATOR_VARIABLE)
            if previous_host is not None and not emulator_host:
                raise FirebaseInitializationError("La configuración efectiva del emulador es incompatible")
            if emulator_host:
                os.environ[EMULATOR_VARIABLE] = emulator_host
            try:
                client = firestore_async.client(app, database_id=settings.firebase_database_id)
            finally:
                if emulator_host and previous_host is None:
                    os.environ.pop(EMULATOR_VARIABLE, None)
                elif emulator_host and previous_host is not None:
                    os.environ[EMULATOR_VARIABLE] = previous_host
    except Exception:
        try:
            firebase_admin.delete_app(app)
        except Exception:
            logger.warning("Firebase: no se pudo liberar una inicialización incompleta")
        raise
    return FirebaseResources(app, client, firebase_admin.delete_app)


class FirebaseRuntime:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._name = f"rikuy-{uuid4().hex}"
        self._resources: FirebaseResources | None = None
        self._lifecycle_lock = asyncio.Lock()
        self._readiness = FirestoreReadiness(settings.firestore_timeout_seconds)

    async def initialize(self) -> None:
        if not self._settings.firebase_enabled:
            return
        async with self._lifecycle_lock:
            if self._resources is not None:
                return
            try:
                self._resources = await run_in_threadpool(_open_firebase, self._settings, self._name)
            except Exception:
                logger.warning("Firebase: no se pudo inicializar Firestore; revise SDK y configuración")
                raise FirebaseInitializationError("No se pudo inicializar Firestore") from None
            if self._settings.firebase_auth_emulator_host:
                # Admin SDK lee esta variable al verificar tokens; la configuración solo la admite en
                # desarrollo y pruebas, con loopback y emulador de Firestore con proyecto demo-*.
                os.environ[AUTH_EMULATOR_VARIABLE] = self._settings.firebase_auth_emulator_host
            mode = "emulador" if self._settings.firestore_emulator_host else "remoto"
            logger.info("Firestore: cliente inicializado en modo %s", mode)

    def get_firestore_client(self) -> "AsyncClient":
        if self._resources is None:
            raise FirebaseInitializationError("El cliente de Firestore no está inicializado")
        return self._resources.client

    def get_auth_app(self) -> "App":
        if self._resources is None:
            raise FirebaseInitializationError("Firebase Authentication no está disponible")
        emulator = self._settings.firebase_auth_emulator_host
        if emulator:
            # Emulator mode: only with the explicitly configured, validated emulator host.
            if os.environ.get(AUTH_EMULATOR_VARIABLE) != emulator:
                raise FirebaseInitializationError("Firebase Authentication no está disponible")
            return self._resources.app
        # Real Auth must never accept emulator-issued unsigned tokens.
        if self._settings.firestore_emulator_host or AUTH_EMULATOR_VARIABLE in os.environ:
            raise FirebaseInitializationError("Firebase Authentication no está disponible")
        return self._resources.app

    async def readiness(self) -> FirestoreStatus:
        if not self._settings.firebase_enabled:
            return "disabled"
        if self._resources is None:
            return "unavailable"
        return await self._readiness.check(self.get_firestore_client())

    async def close(self) -> None:
        async with self._lifecycle_lock:
            resources = self._resources
            if resources is None:
                return
            self._resources = None
            self._readiness = FirestoreReadiness(self._settings.firestore_timeout_seconds)
            try:
                await close_firestore_client(resources.client)
            except Exception:
                logger.warning("Firestore: no se pudo cerrar el cliente")
            finally:
                try:
                    await run_in_threadpool(resources.delete_app, resources.app)
                except Exception:
                    logger.warning("Firebase: no se pudo liberar la aplicación")
