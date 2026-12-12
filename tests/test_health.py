import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


@pytest.fixture(autouse=True)
def clear_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in os.environ:
        if key.lower() in Settings.model_fields:
            monkeypatch.delenv(key)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(Settings(_env_file=None))) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "rikuy-backend",
        "version": "0.4.0",
    }


def test_root(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "name": "Rikuy Backend",
        "version": "0.4.0",
        "description": "Backend de prevención del dengue mediante inteligencia artificial multimodal",
        "docs": "/docs",
    }


@pytest.mark.parametrize(
    ("path", "marker"), [("/docs", "SwaggerUIBundle"), ("/redoc", "redoc")]
)
def test_documentation(client: TestClient, path: str, marker: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert marker in response.text
    assert "/openapi.json" in response.text


def test_openapi(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["openapi"].startswith("3.")
    assert schema["info"]["title"] == "Rikuy Backend"
    assert schema["info"]["version"] == "0.4.0"
    for path, model in (("/", "ServiceInfo"), ("/health", "HealthResponse")):
        operation = schema["paths"][path]["get"]
        assert operation["tags"] == ["Sistema"]
        body = operation["responses"]["200"]["content"]["application/json"]
        assert body["schema"]["$ref"] == f"#/components/schemas/{model}"
        assert schema["components"]["schemas"][model]["type"] == "object"


def test_development_settings() -> None:
    assert Settings(_env_file=None).model_dump() == {
        "app_name": "Rikuy Backend",
        "app_version": "0.4.0",
        "app_env": "development",
        "debug": False,
        "api_host": "127.0.0.1",
        "api_port": 8000,
        "cors_origins": ["http://localhost:3000", "http://127.0.0.1:3000"],
        "firebase_enabled": False,
        "firebase_project_id": None,
        "firebase_credentials_path": None,
        "firebase_database_id": "(default)",
        "firestore_emulator_host": None,
        "firebase_auth_emulator_host": None,
        "firebase_required": False,
        "firestore_timeout_seconds": 5.0,
        "firebase_auth_timeout_seconds": 10.0,
        "privacy_notice_version": "mvp-1",
        "guidance_model_enabled": False,
        "guidance_model_name": "gemma-3-27b-it",
        "guidance_model_api_key": None,
        "guidance_model_timeout_seconds": 20.0,
        "guidance_model_max_concurrency": 4,
        "community_moderation_enabled": False,
        "community_moderation_model": "gemma-4-26b-a4b-it",
        "community_moderation_timeout_seconds": 20.0,
        "gemini_enabled": False,
        "gemini_api_key": None,
        "gemini_model_image": "gemini-3.8-flash",
        "gemini_model_video": "gemini-3.8-flash",
        "gemini_live_model": "gemini-4-live",
        "gemini_timeout_seconds": 30.0,
        "gemini_max_retries": 2,
        "gemini_max_image_bytes": 5_242_880,
        "gemini_max_images_per_request": 5,
        "gemini_max_total_image_bytes": 10_485_760,
        "gemini_max_video_bytes": 12_582_912,
        "gemini_max_video_seconds": 60,
        "gemini_max_concurrent_requests": 2,
        "gemini_private_media_allowed": False,
        "gemini_demo_mode": False,
    }


def test_env_file_and_environment_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        'APP_NAME=Rikuy Test\nAPP_ENV=test\nDEBUG=true\nAPI_PORT=8001\n'
        'CORS_ORIGINS=["https://frontend.example"]\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("API_PORT", "8002")
    settings = Settings(_env_file=env_file)
    assert settings.app_name == "Rikuy Test"
    assert settings.app_env == "test"
    assert settings.debug is True
    assert settings.api_port == 8002
    assert settings.cors_origins == ["https://frontend.example"]
    with TestClient(create_app(settings)) as custom_client:
        response = custom_client.get("/health", headers={"Origin": "https://frontend.example"})
        assert response.headers["access-control-allow-origin"] == "https://frontend.example"


@pytest.mark.parametrize(
    ("key", "value"),
    [("API_PORT", "65536"), ("DEBUG", "maybe"), ("CORS_ORIGINS", '["*"]')],
)
def test_invalid_settings(monkeypatch: pytest.MonkeyPatch, key: str, value: str) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000"])
def test_cors_allows_configured_origins(client: TestClient, origin: str) -> None:
    response = client.get("/health", headers={"Origin": origin})
    assert response.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in response.headers
    preflight = client.options(
        "/health",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin
    assert preflight.headers["access-control-allow-methods"] == "GET, POST, PATCH, PUT, DELETE"


def test_cors_rejects_unconfigured_origin(client: TestClient) -> None:
    origin = "https://unconfigured.example"
    response = client.get("/health", headers={"Origin": origin})
    assert "access-control-allow-origin" not in response.headers
    preflight = client.options(
        "/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )
    assert preflight.status_code == 400
    assert "access-control-allow-origin" not in preflight.headers
