import asyncio
import logging
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from math import isfinite
from time import monotonic
from typing import Literal

from app.ai.knowledge import Knowledge
from app.ai.media import MediaPart
from app.ai.prompts import SYSTEM_PROMPT, prompt_for
from app.ai.schemas import ModelReport
from app.core.config import Settings
from app.core.errors import api_error

logger = logging.getLogger(__name__)
GeminiStatus = Literal["disabled", "configured", "unavailable"]
ModelMode = Literal["images", "video"]
Guard = Callable[[], Awaitable[None]]
LIVE_API_VERSION = "v1beta"


class GeminiRuntime:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = None
        self.knowledge: Knowledge | None = None
        self.active: set[str] = set()
        self.recent: dict[str, deque[float]] = {}

    def initialize(self) -> None:
        if not self.settings.gemini_enabled or not self.settings.gemini_api_key:
            return
        key = self.settings.gemini_api_key.get_secret_value().strip()
        if not key:
            return
        from google import genai
        from google.genai.types import HttpOptions, HttpRetryOptions

        self.knowledge = Knowledge()
        self.client = genai.Client(
            api_key=key, vertexai=False,
            http_options=HttpOptions(
                timeout=int(self.settings.gemini_timeout_seconds * 1000),
                retry_options=HttpRetryOptions(attempts=1),
                async_client_args={"trust_env": False},
            ),
        )

    def status(self) -> GeminiStatus:
        if not self.settings.gemini_enabled:
            return "disabled"
        return "configured" if self.client is not None else "unavailable"

    def require_client(self):
        if not self.settings.gemini_enabled:
            raise api_error(503, "gemini_disabled")
        if not self.settings.gemini_api_key or not self.settings.gemini_api_key.get_secret_value().strip():
            raise api_error(503, "gemini_key_missing")
        if self.client is None:
            raise api_error(503, "gemini_unavailable")
        return self.client.aio

    def model(self, mode: ModelMode) -> str:
        return self.settings.gemini_model_image if mode == "images" else self.settings.gemini_model_video

    @asynccontextmanager
    async def admit(self, uid: str) -> AsyncIterator[None]:
        self.require_client()
        if not self.settings.gemini_demo_mode:
            raise api_error(403, "private_media_blocked")
        if uid in self.active:
            raise api_error(429, "analysis_user_busy")
        if len(self.active) >= self.settings.gemini_max_concurrent_requests:
            raise api_error(429, "analysis_busy")
        now = monotonic()
        for user, history in list(self.recent.items()):
            while history and now - history[0] >= 60:
                history.popleft()
            if not history:
                del self.recent[user]
        if len(self.recent) >= 1024 and uid not in self.recent:
            raise api_error(429, "analysis_busy")
        attempts = self.recent.setdefault(uid, deque())
        if len(attempts) >= 6:
            raise api_error(429, "analysis_rate_limited")
        attempts.append(now)
        self.active.add(uid)
        try:
            yield
        finally:
            self.active.discard(uid)

    async def generate(
        self, mode: ModelMode, media: list[MediaPart], duration: float | None, guard: Guard,
    ) -> str:
        import httpx2
        from google.genai import errors, types

        client = self.require_client()
        if self.knowledge is None:
            raise api_error(503, "gemini_unavailable")
        parts = [types.Part.from_text(text=prompt_for(self.knowledge, images=len(media), duration=duration))]
        parts.extend(types.Part.from_bytes(data=part.data, mime_type=part.mime_type) for part in media)
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_json_schema=ModelReport.model_json_schema(),
            temperature=0.2, candidate_count=1, max_output_tokens=4096,
            thinking_config=types.ThinkingConfig(thinking_level="low"),
        )
        try:
            async with asyncio.timeout(self.settings.gemini_timeout_seconds):
                for attempt in range(self.settings.gemini_max_retries + 1):
                    await guard()
                    try:
                        response = await client.models.generate_content(
                            model=self.model(mode), contents=parts, config=config
                        )
                        return _response_text(response)
                    except errors.APIError as error:
                        status, code, retry = provider_failure(error)
                        delay = _retry_delay(error, attempt)
                    except httpx2.TimeoutException:
                        status, code, retry, delay = 504, "gemini_timeout", True, 0.5 * 2**attempt
                    except (httpx2.TransportError, ConnectionError):
                        status, code, retry, delay = 503, "gemini_network_error", True, 0.5 * 2**attempt
                    except (TypeError, ValueError):
                        raise api_error(502, "gemini_provider_error") from None
                    if not retry or attempt == self.settings.gemini_max_retries:
                        logger.info("Gemini: analysis provider error %s", code)
                        raise api_error(status, code) from None
                    await asyncio.sleep(delay)
        except TimeoutError:
            raise api_error(504, "gemini_timeout") from None
        raise api_error(503, "gemini_unavailable")

    async def close(self) -> None:
        client, self.client = self.client, None
        if client is not None:
            try:
                await client.aio.aclose()
            finally:
                client.close()


def provider_failure(error) -> tuple[int, str, bool]:
    code = error.code
    details = error.details
    if isinstance(details, dict):
        context = details.get("error")
        details = context.get("details", []) if isinstance(context, dict) else []
    if code in {401, 403} or (
        code == 400 and any(
            isinstance(detail, dict) and detail.get("reason") == "API_KEY_INVALID"
            for detail in (details or [])
        )
    ):
        return 503, "gemini_invalid_credentials", False
    if code == 404:
        return 503, "gemini_model_unavailable", False
    if code == 429:
        return 429, "gemini_quota_exhausted", False
    if code in {408, 504}:
        return 504, "gemini_timeout", True
    return 502, "gemini_provider_error", code in {500, 502, 503}


def _retry_delay(error, attempt: int) -> float:
    fallback = 0.5 * 2**attempt
    headers = getattr(error.response, "headers", None)
    value = headers.get("retry-after") if headers else None
    if not value:
        return fallback
    try:
        delay = float(value)
    except (TypeError, ValueError):
        try:
            delay = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return fallback
    return max(0, delay) if isfinite(delay) else fallback


def _response_text(response) -> str:
    feedback = response.prompt_feedback
    reason = getattr(feedback, "block_reason", None)
    if reason and reason != "BLOCKED_REASON_UNSPECIFIED":
        raise api_error(422, "gemini_safety_blocked")
    candidates = response.candidates or []
    if len(candidates) != 1:
        raise api_error(502, "gemini_invalid_response")
    candidate = candidates[0]
    if candidate.finish_reason in {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION", "IMAGE_SAFETY"}:
        raise api_error(422, "gemini_safety_blocked")
    if candidate.finish_reason != "STOP" or candidate.content is None:
        raise api_error(502, "gemini_invalid_response")
    result = "".join(part.text or "" for part in (candidate.content.parts or []) if not part.thought)
    if not result or len(result) > 48_000:
        raise api_error(502, "gemini_invalid_response")
    return result
