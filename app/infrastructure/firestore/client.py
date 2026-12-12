import asyncio
import logging
from time import monotonic
from typing import Literal, TYPE_CHECKING

if TYPE_CHECKING:
    from google.cloud.firestore_v1 import AsyncClient

FirestoreStatus = Literal["disabled", "available", "unavailable"]
logger = logging.getLogger(__name__)
PROBE_CACHE_SECONDS = 2.0


class FirestoreReadiness:
    def __init__(self, timeout: float) -> None:
        self._timeout = timeout
        self._lock = asyncio.Lock()
        self._cached: FirestoreStatus = "unavailable"
        self._expires_at = 0.0

    async def check(self, client: "AsyncClient") -> FirestoreStatus:
        async with self._lock:
            if monotonic() < self._expires_at:
                return self._cached
            try:
                async with asyncio.timeout(self._timeout):
                    await client.document("_rikuy_system/readiness").get(
                        field_paths=["probe"], retry=None, timeout=self._timeout
                    )
            except Exception:
                if self._cached == "available" or not self._expires_at:
                    logger.warning("Firestore: lectura de readiness no disponible")
                self._cached = "unavailable"
            else:
                self._cached = "available"
            self._expires_at = monotonic() + PROBE_CACHE_SECONDS
            return self._cached


async def close_firestore_client(client: "AsyncClient") -> None:
    # La API de alto nivel no expone el transporte creado de forma perezosa.
    gapic = client._firestore_api_internal
    if gapic is not None:
        await gapic.transport.close()
    client.close()
