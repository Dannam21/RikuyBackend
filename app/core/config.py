import re
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, StringConstraints, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

NonBlankString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE, env_file_encoding="utf-8", env_ignore_empty=True, hide_input_in_errors=True
    )

    app_name: NonBlankString = "Rikuy Backend"
    app_version: NonBlankString = "0.3.0"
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
    firebase_required: bool = False
    firestore_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    firebase_auth_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    privacy_notice_version: NonBlankString = Field(default="mvp-1", max_length=32)

    @model_validator(mode="after")
    def validate_firebase(self) -> Self:
        if self.firebase_required and not self.firebase_enabled:
            raise ValueError("FIREBASE_REQUIRED requiere FIREBASE_ENABLED")
        if self.firestore_emulator_host and self.app_env not in {"development", "test"}:
            raise ValueError("El emulador solo se admite en desarrollo y pruebas")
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
