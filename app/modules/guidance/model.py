"""Adaptador del modelo de redacción (Gemma mediante la REST de Gemini API).

El modelo solo redacta a partir de fragmentos entregados por el backend. No recibe
herramientas, credenciales ni acceso a datos: el backend decide qué consultar.
"""

import asyncio
from typing import Protocol

import httpx

from app.core.config import Settings

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class ModelUnavailableError(Exception):
    """El proveedor no devolvió una respuesta utilizable."""


class GuidanceModel(Protocol):
    async def generate(self, prompt: str) -> str: ...


class GemmaModel:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        if settings.guidance_key is None:
            raise ValueError("Falta la clave del modelo")
        self._api_key = settings.guidance_key
        self._url = API_URL.format(model=settings.guidance_model_name)
        self._timeout = settings.guidance_model_timeout_seconds
        self._semaphore = asyncio.Semaphore(settings.guidance_model_max_concurrency)
        self._transport = transport

    async def generate(self, prompt: str) -> str:
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 400},
        }
        headers = {"x-goog-api-key": self._api_key.get_secret_value()}
        async with self._semaphore:
            try:
                async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
                    response = await client.post(self._url, json=body, headers=headers)
                response.raise_for_status()
                parts = response.json()["candidates"][0]["content"]["parts"]
                text = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
            except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
                raise ModelUnavailableError from None
        if not text.strip():
            raise ModelUnavailableError
        return text
