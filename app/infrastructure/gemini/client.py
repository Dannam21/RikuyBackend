"""Adaptador del SDK google-genai.

Único punto que conoce la clave de Gemini. No registra contenido, prompts, imágenes ni tokens.
Las imágenes llegan como bytes ya saneados y viajan inline (sin Files API ni caché explícita).
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from app.core.config import Settings

logger = logging.getLogger(__name__)
API_VERSION = "v1beta"


class GeminiUnavailableError(Exception):
    """El proveedor no respondió o devolvió un error. El mensaje nunca incluye datos del proveedor."""


@dataclass(frozen=True)
class LiveToken:
    name: str
    expires_at: datetime


class GeminiGateway(Protocol):
    async def generate_json(
        self, model: str, prompt: str, images: list[bytes], schema: dict[str, Any]
    ) -> str: ...

    async def create_live_token(
        self, model: str, live_config: dict[str, Any], expire_time: datetime, new_session_expire_time: datetime
    ) -> LiveToken: ...


class GeminiClient:
    def __init__(self, settings: Settings) -> None:
        from google import genai
        from google.genai import types

        if settings.gemini_api_key is None:
            raise ValueError("Falta GEMINI_API_KEY")
        self._types = types
        self._client = genai.Client(
            api_key=settings.gemini_api_key.get_secret_value(),
            http_options=types.HttpOptions(
                api_version=API_VERSION, timeout=int(settings.gemini_timeout_seconds * 1000)
            ),
        )
        self._semaphore = asyncio.Semaphore(settings.gemini_max_concurrent_requests)

    async def generate_json(
        self, model: str, prompt: str, images: list[bytes], schema: dict[str, Any]
    ) -> str:
        types = self._types
        parts = [types.Part.from_bytes(data=image, mime_type="image/jpeg") for image in images]
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=schema,
            temperature=0.2,
        )
        async with self._semaphore:
            try:
                response = await self._client.aio.models.generate_content(
                    model=model, contents=[*parts, prompt], config=config
                )
                text = response.text
            except Exception:
                logger.warning("Gemini: la generación falló")
                raise GeminiUnavailableError from None
        if not text:
            raise GeminiUnavailableError
        return text

    async def create_live_token(
        self, model: str, live_config: dict[str, Any], expire_time: datetime, new_session_expire_time: datetime
    ) -> LiveToken:
        config = {
            "uses": 1,
            "expire_time": expire_time,
            "new_session_expire_time": new_session_expire_time,
            "live_connect_constraints": {"model": model, "config": live_config},
            "lock_additional_fields": [],
        }
        async with self._semaphore:
            try:
                token = await self._client.aio.auth_tokens.create(config=config)
            except Exception:
                logger.warning("Gemini Live: no se pudo crear el token efímero")
                raise GeminiUnavailableError from None
        if not token.name:
            raise GeminiUnavailableError
        return LiveToken(name=token.name, expires_at=expire_time)
