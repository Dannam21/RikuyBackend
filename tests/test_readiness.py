import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from app.core import firebase
from app.core.config import Settings
from app.infrastructure.firestore import client as firestore_module
from app.main import create_app


@pytest.fixture
def firestore(monkeypatch: pytest.MonkeyPatch) -> Mock:
    client = Mock()
    client._firestore_api_internal = None
    client.document.return_value = SimpleNamespace(get=AsyncMock())
    resources = firebase.FirebaseResources(object(), client, Mock())
    monkeypatch.setattr(firebase, "_open_firebase", Mock(return_value=resources))
    return client


def enabled_settings(**overrides: object) -> Settings:
    return Settings(
        _env_file=None, firebase_enabled=True, firebase_project_id="example-dev", **overrides
    )


def test_readiness_disabled() -> None:
    with TestClient(create_app(Settings(_env_file=None, firebase_enabled=False))) as client:
        response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "dependencies": {"firestore": "disabled"}}
    assert response.headers["cache-control"] == "no-store"


def test_readiness_reads_once_with_cache_and_health_never_reads(firestore: Mock) -> None:
    with TestClient(create_app(enabled_settings())) as client:
        assert client.get("/health").json()["version"] == "0.2.0"
        firestore.document.assert_not_called()
        response = client.get("/ready")
        assert client.get("/ready").json() == response.json()
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "dependencies": {"firestore": "available"}}
    firestore.document.assert_called_once_with("_rikuy_system/readiness")
    firestore.document.return_value.get.assert_awaited_once_with(
        field_paths=["probe"], retry=None, timeout=5.0
    )
    firestore.document.return_value.get.assert_awaited_once()


def test_readiness_hides_sdk_error_from_response_and_logs(
    firestore: Mock, caplog: pytest.LogCaptureFixture
) -> None:
    details = "C:/private/location key-content example-dev"
    firestore.document.return_value.get.side_effect = RuntimeError(details)
    with TestClient(create_app(enabled_settings())) as client:
        response = client.get("/ready")
        assert client.get("/health").status_code == 200
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "dependencies": {"firestore": "unavailable"}}
    for marker in details.split():
        assert marker not in caplog.text + response.text


def test_readiness_enforces_timeout(firestore: Mock) -> None:
    cancelled = Mock()

    async def stalled(**kwargs: object) -> None:
        try:
            await asyncio.Future()
        finally:
            cancelled()

    firestore.document.return_value.get.side_effect = stalled
    with TestClient(create_app(enabled_settings(firestore_timeout_seconds=0.02))) as client:
        response = client.get("/ready")
    assert response.status_code == 503
    cancelled.assert_called_once()


def test_readiness_coalesces_concurrent_checks(firestore: Mock) -> None:
    async def exercise() -> None:
        runtime = firebase.FirebaseRuntime(enabled_settings())
        await runtime.initialize()
        try:
            assert await asyncio.gather(runtime.readiness(), runtime.readiness()) == [
                "available", "available"
            ]
        finally:
            await runtime.close()

    asyncio.run(exercise())
    firestore.document.return_value.get.assert_awaited_once()


def test_readiness_rechecks_after_an_unavailable_cache_entry_expires(
    firestore: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Mock(return_value=100.0)
    monkeypatch.setattr(firestore_module, "monotonic", clock)
    read = firestore.document.return_value.get
    read.side_effect = [TimeoutError(), Mock(exists=False)]
    with TestClient(create_app(enabled_settings())) as client:
        assert client.get("/ready").status_code == 503
        clock.return_value += 1.0
        assert client.get("/ready").status_code == 503
        clock.return_value += 2.0
        assert client.get("/ready").json()["dependencies"]["firestore"] == "available"
    assert read.await_count == 2


@pytest.mark.parametrize("required", [False, True])
def test_startup_error_policy(monkeypatch: pytest.MonkeyPatch, required: bool) -> None:
    monkeypatch.setattr(firebase, "_open_firebase", Mock(side_effect=RuntimeError("private-file")))
    app = create_app(enabled_settings(firebase_required=required))
    if required:
        with pytest.raises(firebase.FirebaseInitializationError, match="No se pudo inicializar"):
            with TestClient(app):
                pytest.fail("El inicio obligatorio debió fallar")
    else:
        with TestClient(app) as client:
            assert client.get("/health").status_code == 200
            assert client.get("/ready").status_code == 503


def test_openapi_documents_readiness() -> None:
    with TestClient(create_app(Settings(_env_file=None, firebase_enabled=False))) as client:
        schema = client.get("/openapi.json").json()
    responses = schema["paths"]["/ready"]["get"]["responses"]
    for code in ("200", "503"):
        assert responses[code]["content"]["application/json"]["schema"]["$ref"] == (
            "#/components/schemas/ReadinessResponse"
        )
