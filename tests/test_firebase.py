import asyncio
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.core import firebase
from app.core.config import Settings


@pytest.fixture
def sdk(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    admin = ModuleType("firebase_admin")
    admin.initialize_app = Mock()
    admin.delete_app = Mock()
    admin.credentials = SimpleNamespace(Certificate=Mock())
    client = Mock()
    client._firestore_api_internal = SimpleNamespace(transport=SimpleNamespace(close=AsyncMock()))
    admin.firestore_async = SimpleNamespace(client=Mock(return_value=client))
    google_credentials = ModuleType("google.auth.credentials")
    google_credentials.AnonymousCredentials = Mock()
    monkeypatch.setitem(sys.modules, "firebase_admin", admin)
    monkeypatch.setitem(sys.modules, "google.auth.credentials", google_credentials)
    monkeypatch.delenv(firebase.EMULATOR_VARIABLE, raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    return admin


def test_disabled_does_not_initialize_sdk(sdk: ModuleType) -> None:
    runtime = firebase.FirebaseRuntime(Settings(_env_file=None, firebase_enabled=False))

    async def exercise() -> None:
        await runtime.initialize()
        assert await runtime.readiness() == "disabled"
        await runtime.close()

    asyncio.run(exercise())
    sdk.initialize_app.assert_not_called()
    sdk.firestore_async.client.assert_not_called()


def test_initialize_once_reuse_and_cleanup(sdk: ModuleType) -> None:
    runtime = firebase.FirebaseRuntime(
        Settings(_env_file=None, firebase_enabled=True, firebase_project_id="example-dev",
                 firebase_database_id="dev-rikuy")
    )
    other_app = object()
    sdk.get_app = Mock(return_value=other_app)
    sdk.storage = SimpleNamespace(bucket=Mock(side_effect=AssertionError("Storage no pertenece a esta etapa")))
    client = sdk.firestore_async.client.return_value

    async def exercise() -> None:
        await asyncio.gather(runtime.initialize(), runtime.initialize())
        assert runtime.get_firestore_client() is client
        assert runtime.get_firestore_client() is client
        await runtime.close()
        await runtime.close()

    asyncio.run(exercise())
    sdk.initialize_app.assert_called_once()
    args, kwargs = sdk.initialize_app.call_args
    assert args == (None, {"projectId": "example-dev", "httpTimeout": 10.0})
    assert kwargs["name"].startswith("rikuy-")
    sdk.firestore_async.client.assert_called_once_with(
        sdk.initialize_app.return_value, database_id="dev-rikuy"
    )
    sdk.delete_app.assert_called_once_with(sdk.initialize_app.return_value)
    client._firestore_api_internal.transport.close.assert_awaited_once()
    client.close.assert_called_once()
    sdk.credentials.Certificate.assert_not_called()
    sdk.storage.bucket.assert_not_called()
    sdk.get_app.assert_not_called()


def test_emulator_uses_anonymous_credentials_and_restores_environment(
    sdk: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "should-not-be-used")
    settings = Settings(
        _env_file=None, firebase_enabled=True, firebase_project_id="demo-rikuy",
        firestore_emulator_host="localhost:8080",
    )
    original_client = sdk.firestore_async.client.return_value

    def create_client(app: object, *, database_id: str) -> Mock:
        assert os.environ[firebase.EMULATOR_VARIABLE] == "127.0.0.1:8080"
        return original_client

    sdk.firestore_async.client.side_effect = create_client
    resources = firebase._open_firebase(settings, "rikuy-test")
    assert resources.client is original_client
    anonymous = sys.modules["google.auth.credentials"].AnonymousCredentials
    sdk.initialize_app.assert_called_once_with(
        anonymous.return_value, {"projectId": "demo-rikuy", "httpTimeout": 10.0}, name="rikuy-test"
    )
    assert firebase.EMULATOR_VARIABLE not in os.environ
    sdk.credentials.Certificate.assert_not_called()


@pytest.mark.parametrize("ambient_host", ["127.0.0.1:8080", ""])
def test_locked_target_cannot_switch_to_emulator(
    sdk: ModuleType, monkeypatch: pytest.MonkeyPatch, ambient_host: str
) -> None:
    settings = Settings(
        _env_file=None, firebase_enabled=True, firebase_project_id="example-dev"
    )
    monkeypatch.setenv(firebase.EMULATOR_VARIABLE, ambient_host)
    with pytest.raises(firebase.FirebaseInitializationError):
        asyncio.run(firebase.FirebaseRuntime(settings).initialize())
    sdk.firestore_async.client.assert_not_called()
    sdk.delete_app.assert_called_once_with(sdk.initialize_app.return_value)


def test_sdk_failure_cleans_partial_app_and_logs_safe_message(
    sdk: ModuleType, caplog: pytest.LogCaptureFixture
) -> None:
    sdk.firestore_async.client.side_effect = RuntimeError("private-key-content path/private.json")
    runtime = firebase.FirebaseRuntime(
        Settings(_env_file=None, firebase_enabled=True, firebase_project_id="example-dev")
    )
    with pytest.raises(firebase.FirebaseInitializationError, match="No se pudo inicializar") as error:
        asyncio.run(runtime.initialize())
    assert "private" not in str(error.value)
    assert "private" not in caplog.text
    sdk.delete_app.assert_called_once_with(sdk.initialize_app.return_value)


@pytest.mark.parametrize("path_kind", ["relative", "missing", "in_workspace"])
def test_invalid_credentials_path(
    sdk: ModuleType, path_kind: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    paths = {
        "relative": Path("private.json"),
        "missing": tmp_path / "private.json",
        "in_workspace": firebase.ENV_FILE.with_name(".env.example"),
    }
    settings = Settings(
        _env_file=None, firebase_enabled=True, firebase_project_id="example-dev",
        firebase_credentials_path=str(paths[path_kind]),
    )
    with pytest.raises(firebase.FirebaseInitializationError) as error:
        asyncio.run(firebase.FirebaseRuntime(settings).initialize())
    assert str(paths[path_kind]) not in str(error.value) + caplog.text + repr(settings)
    sdk.initialize_app.assert_not_called()


def test_external_certificate_path_is_passed_without_logging(
    sdk: ModuleType, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    from tempfile import TemporaryDirectory

    # No se fabrica ningún JSON de credenciales. La carga del SDK está sustituida.
    with TemporaryDirectory() as directory:
        path = Path(directory) / "credential-test-marker"
        path.touch()
        settings = Settings(
            _env_file=None, firebase_enabled=True, firebase_project_id="example-dev",
            firebase_credentials_path=str(path),
        )
        firebase._open_firebase(settings, "rikuy-test")
    sdk.credentials.Certificate.assert_called_once_with(str(path.resolve()))
    assert str(path) not in caplog.text + repr(settings)


def test_production_rejects_adc_json_override(sdk: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(
        _env_file=None, firebase_enabled=True, firebase_project_id="example-dev", app_env="production"
    )
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "should-not-be-used")
    with pytest.raises(firebase.FirebaseInitializationError):
        asyncio.run(firebase.FirebaseRuntime(settings).initialize())
    sdk.initialize_app.assert_not_called()


def test_local_adc_override_rejects_a_path_inside_the_workspace(
    sdk: ModuleType, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = firebase.ENV_FILE.with_name(".env.example")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(path))
    settings = Settings(
        _env_file=None, firebase_enabled=True, firebase_project_id="example-dev"
    )
    with pytest.raises(firebase.FirebaseInitializationError) as error:
        asyncio.run(firebase.FirebaseRuntime(settings).initialize())
    assert str(path) not in str(error.value) + caplog.text
    sdk.initialize_app.assert_not_called()
