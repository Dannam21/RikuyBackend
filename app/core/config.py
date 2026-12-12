import re
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, StringConstraints, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

NonBlankString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
MODEL_PATTERN = r"^[a-z0-9][a-z0-9.-]{1,62}$"
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE, env_file_encoding="utf-8", env_ignore_empty=True, hide_input_in_errors=True
    )

    app_name: NonBlankString = "Rikuy Backend"
    app_version: NonBlankString = "0.4.0"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False
    api_host: NonBlankString = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    firebase_enabled: bool = False
    firebase_project_id: str | None = Field(default=None, repr=False)
    firebase_credentials_path: SecretStr | None = None
    firebase_database_id: str = Field(default="(default)", repr=False)
    firestore_emulator_host: str | None = Field(default=None, repr=False)
    firebase_auth_emulator_host: str | None = Field(default=None, repr=False)
    firebase_required: bool = False
    firestore_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    firebase_auth_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    privacy_notice_version: NonBlankString = Field(default="mvp-1", max_length=32)

    guidance_model_enabled: bool = False
    guidance_model_name: str = Field(default="gemma-3-27b-it", pattern=MODEL_PATTERN)
    guidance_model_api_key: SecretStr | None = None
    guidance_model_timeout_seconds: float = Field(default=20.0, gt=0, le=60)
    guidance_model_max_concurrency: int = Field(default=4, ge=1, le=32)

    community_moderation_enabled: bool = False
    community_moderation_model: str = Field(default="gemma-4-26b-a4b-it", pattern=MODEL_PATTERN)
    community_moderation_timeout_seconds: float = Field(default=20.0, gt=0, le=60)

    gemini_enabled: bool = False
    gemini_api_key: SecretStr | None = None
    gemini_model_image: str = Field(default="gemini-3.8-flash", pattern=MODEL_PATTERN)
    gemini_model_video: str = Field(default="gemini-3.8-flash", pattern=MODEL_PATTERN)
    gemini_live_model: str = Field(default="gemini-4-live", pattern=MODEL_PATTERN)
    gemini_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)
    gemini_max_image_bytes: int = Field(default=5_242_880, ge=1024, le=20_971_520)
    gemini_max_images_per_request: int = Field(default=5, ge=1, le=10)
    gemini_max_total_image_bytes: int = Field(default=10_485_760, ge=1024, le=41_943_040)
    gemini_max_video_bytes: int = Field(default=12_582_912, ge=1024, le=104_857_600)
    gemini_max_video_seconds: int = Field(default=60, ge=1, le=600)
    gemini_max_concurrent_requests: int = Field(default=2, ge=1, le=16)
    gemini_private_media_allowed: bool = False
    gemini_demo_mode: bool = False

    @property
    def guidance_key(self) -> SecretStr | None:
        """Clave del modelo de orientación; usa GEMINI_API_KEY si no hay una propia."""
        return self.guidance_model_api_key or self.gemini_api_key

    @model_validator(mode="after")
    def validate_models(self) -> Self:
        def present(key: SecretStr | None) -> bool:
            return bool(key and key.get_secret_value().strip())

        if self.community_moderation_enabled and not present(self.guidance_key):
            raise ValueError("COMMUNITY_MODERATION_ENABLED requiere GUIDANCE_MODEL_API_KEY o GEMINI_API_KEY")
        if self.guidance_model_enabled and not present(self.guidance_key):
            raise ValueError("GUIDANCE_MODEL_ENABLED requiere GUIDANCE_MODEL_API_KEY o GEMINI_API_KEY")
        if self.gemini_enabled and not present(self.gemini_api_key):
            raise ValueError("GEMINI_ENABLED requiere GEMINI_API_KEY")
        if self.gemini_max_total_image_bytes < self.gemini_max_image_bytes:
            raise ValueError("GEMINI_MAX_TOTAL_IMAGE_BYTES debe ser al menos GEMINI_MAX_IMAGE_BYTES")
        return self

    @model_validator(mode="after")
    def validate_firebase(self) -> Self:
        if self.firebase_required and not self.firebase_enabled:
            raise ValueError("FIREBASE_REQUIRED requiere FIREBASE_ENABLED")
        if self.firestore_emulator_host and self.app_env not in {"development", "test"}:
            raise ValueError("El emulador solo se admite en desarrollo y pruebas")
        if self.firebase_auth_emulator_host:
            if self.app_env not in {"development", "test"}:
                raise ValueError("El emulador de Auth solo se admite en desarrollo y pruebas")
            if not self.firestore_emulator_host:
                raise ValueError("El emulador de Auth requiere también el emulador de Firestore")
            host, _, port = self.firebase_auth_emulator_host.rpartition(":")
            if host not in {"localhost", "127.0.0.1", "[::1]"} or not re.fullmatch(r"[0-9]{1,5}", port):
                raise ValueError("FIREBASE_AUTH_EMULATOR_HOST debe ser una dirección loopback host:puerto")
        if self.firebase_credentials_path and self.app_env == "production":
            raise ValueError("Producción requiere ADC sin un archivo de clave configurado")
        if not self.firebase_enabled:
            return self

        project_id = self.firebase_project_id
        if not project_id or not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project_id):
            raise ValueError("FIREBASE_PROJECT_ID debe ser un identificador válido cuando Firebase está habilitado")
        database_id = self.firebase_database_id
        if database_id != "(default)" and not re.fullmatch(
            r"(?![0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$)[a-z][a-z0-9-]{2,61}[a-z0-9]",
            database_id,
        ):
            raise ValueError("FIREBASE_DATABASE_ID debe ser (default) o un identificador válido")
        if self.firestore_emulator_host:
            host, _, port = self.firestore_emulator_host.rpartition(":")
            if (
                host not in {"localhost", "127.0.0.1", "[::1]"}
                or not re.fullmatch(r"[0-9]{1,5}", port)
                or not 1 <= int(port) <= 65535
            ):
                raise ValueError("FIRESTORE_EMULATOR_HOST debe ser una dirección loopback host:puerto")
            if not project_id.startswith("demo-") or self.firebase_credentials_path:
                raise ValueError("El emulador requiere un proyecto demo-* y ninguna ruta de credenciales")
            if host == "localhost":
                self.firestore_emulator_host = f"127.0.0.1:{port}"
        elif project_id.startswith("demo-"):
            raise ValueError("Un proyecto demo-* requiere configurar el emulador")
        return self

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            if any(char.isspace() or char in "*\\/?#" for char in origin.split("://", 1)[-1]):
                raise ValueError("CORS_ORIGINS requiere orígenes HTTP(S) explícitos")
            url = urlsplit(origin)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or url.username is not None
                or origin != f"{url.scheme}://{url.netloc}"
                or url.port == 0
            ):
                raise ValueError("CORS_ORIGINS requiere esquema, host y puerto opcional")
        return origins
