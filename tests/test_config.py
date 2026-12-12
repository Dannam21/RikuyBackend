from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.fixture(autouse=True)
def clear_firebase_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in Settings.model_fields:
        monkeypatch.delenv(key.upper(), raising=False)
        monkeypatch.delenv(key.lower(), raising=False)


def test_firebase_disabled_by_default() -> None:
    settings = Settings(_env_file=None)
    assert settings.firebase_enabled is False
    assert settings.firebase_required is False
    assert settings.firebase_project_id is None
    assert settings.firebase_database_id == "(default)"
    assert settings.firestore_timeout_seconds == 5.0


def test_firebase_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "FIREBASE_ENABLED=true\nFIREBASE_PROJECT_ID=demo-rikuy\n"
        "FIREBASE_DATABASE_ID=dev-rikuy\nFIRESTORE_EMULATOR_HOST=localhost:8080\n"
        "FIREBASE_CREDENTIALS_PATH=\nFIRESTORE_TIMEOUT_SECONDS=2.5\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("FIRESTORE_TIMEOUT_SECONDS", "3")
    settings = Settings(_env_file=env_file)
    assert settings.firebase_enabled is True
    assert settings.firebase_project_id == "demo-rikuy"
    assert settings.firebase_database_id == "dev-rikuy"
    assert settings.firestore_emulator_host == "127.0.0.1:8080"
    assert settings.firebase_credentials_path is None
    assert settings.firestore_timeout_seconds == 3


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"firebase_enabled": True}, "FIREBASE_PROJECT_ID"),
        ({"firebase_required": True}, "FIREBASE_REQUIRED"),
        ({"firestore_timeout_seconds": 0}, "greater than 0"),
        ({"firestore_timeout_seconds": 31}, "less than or equal to 30"),
        ({"app_env": "production", "firestore_emulator_host": "127.0.0.1:8080"}, "emulador"),
        ({"app_env": "production", "firebase_credentials_path": "privado"}, "Producción"),
        (
            {"firebase_enabled": True, "firebase_project_id": "demo-rikuy"},
            "requiere configurar el emulador",
        ),
        (
            {"firebase_enabled": True, "firebase_project_id": "example-dev",
             "firestore_emulator_host": "127.0.0.1:8080"},
            "proyecto demo",
        ),
        (
            {"firebase_enabled": True, "firebase_project_id": "demo-rikuy",
             "firestore_emulator_host": "example.invalid:8080"},
            "loopback",
        ),
        (
            {"firebase_enabled": True, "firebase_project_id": "demo-rikuy",
             "firestore_emulator_host": "127.0.0.1:8080", "firebase_credentials_path": "privado"},
            "ninguna ruta",
        ),
        (
            {"firebase_enabled": True, "firebase_project_id": "example-dev", "firebase_database_id": "../db"},
            "FIREBASE_DATABASE_ID",
        ),
    ],
)
def test_reject_invalid_firebase_settings(overrides: dict[str, object], expected: str) -> None:
    with pytest.raises(ValidationError, match=expected) as error:
        Settings(_env_file=None, **overrides)
    assert "privado" not in str(error.value)
