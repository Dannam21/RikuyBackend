import asyncio
from collections.abc import Iterator
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from firebase_admin import auth
from google.api_core.exceptions import ServiceUnavailable

from app.api.dependencies import get_repository
from app.core.config import Settings
from app.core.firebase import FirebaseRuntime
from app.main import create_app
from app.modules.users.schemas import ProfileInput
from app.modules.users.service import UserService

ALICE = {"Authorization": "Bearer synthetic.alice.signature"}
BOB = {"Authorization": "Bearer synthetic.bob.signature"}
COORDINATES = {"latitude": -12.125, "longitude": -77.125, "source": "gps", "accuracy_meters": 3}
MISSING_ID = "0" * 32


class MemoryView:
    def __init__(self, documents):
        self.documents = documents
        self.wrote = False

    async def get(self, path):
        assert not self.wrote, "Firestore exige lecturas antes de escrituras"
        return deepcopy(self.documents.get(path))

    async def list(self, path, filters, limit, after):
        assert not self.wrote
        prefix = f"{path}/"
        return [
            deepcopy(document)
            for key, document in sorted(self.documents.items())
            if key.startswith(prefix) and "/" not in key[len(prefix):]
            and key[len(prefix):] > (after or "")
            and all(document.get(field) == expected for field, expected in filters.items())
        ][:limit]

    def set(self, path, data):
        self.wrote = True
        self.documents[path] = deepcopy(data)

    def delete(self, path):
        self.wrote = True
        self.documents.pop(path, None)


class MemoryRepository(MemoryView):
    def __init__(self):
        super().__init__({})
        self.lock = asyncio.Lock()

    async def atomic(self, operation):
        async with self.lock:
            transaction = MemoryView(deepcopy(self.documents))
            result = await operation(transaction)
            self.documents = transaction.documents
            return result


@pytest.fixture
def local_api(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, MemoryRepository, Mock]]:
    application = create_app(Settings(_env_file=None, firebase_enabled=False))
    repository = MemoryRepository()
    firebase_app = object()
    monkeypatch.setattr(FirebaseRuntime, "get_auth_app", lambda self: firebase_app)

    def verify(token, *, app, check_revoked):
        assert app is firebase_app
        assert check_revoked is True
        return {"uid": token.split(".")[1], "email": "ignored@example.invalid", "role": "admin"}

    verifier = Mock(side_effect=verify)
    monkeypatch.setattr(auth, "verify_id_token", verifier)
    application.dependency_overrides[get_repository] = lambda: repository
    with TestClient(application) as client:
        yield client, repository, verifier


def error(response, status, code):
    assert response.status_code == status
    assert response.json() == {"detail": {"code": code}}


def home(client, headers=ALICE, name="Vivienda sintética"):
    response = client.post("/api/homes", headers=headers, json={"name": name, "housing_type": "house"})
    assert response.status_code == 201
    return response.json()


def room(client, parent, headers=ALICE):
    response = client.post(
        f"/api/homes/{parent}/rooms", headers=headers, json={"name": "Patio de prueba", "room_type": "patio"}
    )
    assert response.status_code == 201
    return response.json()["id"]


def consent(client, purpose, granted=True, headers=ALICE):
    body = {"granted": granted, "notice_version": "mvp-1"} if granted else {"granted": False}
    response = client.put(f"/api/users/me/consents/{purpose}", headers=headers, json=body)
    assert response.status_code == 200
    return response.json()


def inspect_home(client, parent, *, mode="images", room_id=None, headers=ALICE):
    return client.post(
        "/api/inspections", headers=headers, json={"home_id": parent, "mode": mode, "room_id": room_id}
    )


@pytest.mark.parametrize(
    ("exception", "status", "code"),
    [
        (auth.InvalidIdTokenError, 401, "invalid_token"),
        (auth.ExpiredIdTokenError, 401, "token_expired"),
        (auth.RevokedIdTokenError, 401, "token_revoked"),
        (auth.UserDisabledError, 403, "user_disabled"),
        (auth.UserNotFoundError, 401, "invalid_token"),
        (auth.CertificateFetchError, 503, "auth_unavailable"),
    ],
)
def test_sdk_errors_are_sanitized(local_api, exception, status, code):
    client, _, verifier = local_api
    failure = exception.__new__(exception)
    Exception.__init__(failure, "synthetic-private-provider-information")
    verifier.side_effect = failure
    response = client.get("/api/users/me", headers=ALICE)
    error(response, status, code)
    assert (response.headers.get("WWW-Authenticate") == "Bearer") is (status == 401)
    assert response.headers["cache-control"] == "no-store"


def test_missing_duplicate_malformed_and_unavailable_auth(monkeypatch):
    with TestClient(create_app(Settings(_env_file=None, firebase_enabled=False))) as client:
        missing = client.get("/api/homes")
        error(missing, 401, "authentication_required")
        error(client.get("/api/homes", headers={"Authorization": "Basic eA=="}), 401, "invalid_token")
        error(client.get("/api/homes", headers=list(ALICE.items()) * 2), 401, "invalid_token")
        error(client.get("/api/homes", headers=ALICE), 503, "auth_unavailable")
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    # 0.4.0: la variable del emulador sin emulador de Firestore invalida la configuración al leerla.
    with pytest.raises(ValidationError):
        Settings(_env_file=None, firebase_enabled=False)
    # Aunque la configuración se construyera sin validar, Auth real sigue rechazando el emulador.
    runtime = FirebaseRuntime(Settings.model_construct(firebase_enabled=False))
    runtime._resources = SimpleNamespace(app=object())
    from app.core.firebase import FirebaseInitializationError

    with pytest.raises(FirebaseInitializationError):
        runtime.get_auth_app()


def test_no_client_uid_or_token_claim_privileges(local_api):
    client, repository, _ = local_api
    endpoint = "/api/users/me/profile"
    error(client.get("/api/users/me", headers=ALICE), 404, "profile_not_found")
    payload = {"display_name": "Alias sintético"}
    response = client.post(endpoint, headers=ALICE, json=payload)
    assert response.status_code == 200
    profile = response.json()
    assert profile["uid"] == "alice" and profile["role"] == "resident"
    assert "email" not in profile and "email" not in repository.documents["users/alice"]
    assert client.get("/api/users/me", headers=ALICE).json() == profile
    assert client.post(endpoint, headers=ALICE, json={"display_name": "Otro"}).json() == profile
    response = client.patch(endpoint, headers=ALICE, json={"display_name": "Actualizado"})
    assert response.json() | {"display_name": profile["display_name"], "updated_at": profile["updated_at"]} == profile
    assert response.json()["display_name"] == "Actualizado"
    for field in ("uid", "role", "status", "email", "created_at", "updated_at"):
        for method in ("POST", "PATCH"):
            error(client.request(method, endpoint, headers=ALICE, json=payload | {field: "private"}), 422, "invalid_request")
    error(client.get("/api/users/me", headers=BOB), 404, "profile_not_found")


def test_concurrent_profile_create_preserves_first_profile():
    service = UserService(MemoryRepository(), "synthetic-user")

    async def exercise():
        return await asyncio.gather(
            service.create(ProfileInput(display_name="Primero")),
            service.create(ProfileInput(display_name="Segundo")),
        )

    first, second = asyncio.run(exercise())
    assert first == second


def test_home_ownership_pagination_update_and_archive(local_api):
    client, _, _ = local_api
    owned = [home(client)["id"] for _ in range(3)]
    foreign = home(client, BOB)["id"]
    first = client.get("/api/homes?limit=2", headers=ALICE).json()
    second = client.get(f"/api/homes?limit=2&cursor={first['next_cursor']}", headers=ALICE).json()
    assert [item["id"] for item in first["items"] + second["items"]] == sorted(owned)
    assert second["next_cursor"] is None
    for query in ("limit=0", "limit=51", "cursor=malformed"):
        error(client.get(f"/api/homes?{query}", headers=ALICE), 422, "invalid_request")
    for method in ("GET", "PATCH", "DELETE"):
        options = {"json": {"name": "Otro"}} if method == "PATCH" else {}
        error(client.request(method, f"/api/homes/{foreign}", headers=ALICE, **options), 404, "home_not_found")
    endpoint = f"/api/homes/{owned[0]}"
    assert client.patch(endpoint, headers=ALICE, json={"household_size": 3}).json()["household_size"] == 3
    assert client.patch(endpoint, headers=ALICE, json={"household_size": None}).json()["household_size"] is None
    for payload in ({"name": None}, {}, {"owner_uid": "bob"}, {"district_code": "inventado"}):
        error(client.patch(endpoint, headers=ALICE, json=payload), 422, "invalid_request")
    assert client.delete(endpoint, headers=ALICE).status_code == 204
    assert client.delete(endpoint, headers=ALICE).status_code == 204
    error(client.get(endpoint, headers=ALICE), 404, "home_not_found")
    assert len(client.get("/api/homes", headers=ALICE).json()["items"]) == 2


def test_room_requires_its_home_and_an_active_owned_parent(local_api):
    client, _, _ = local_api
    main, other = home(client)["id"], home(client)["id"]
    room_id = room(client, main)
    endpoint = f"/api/homes/{main}/rooms/{room_id}"
    assert client.get(endpoint, headers=ALICE).json()["home_id"] == main
    assert client.get(f"/api/homes/{main}/rooms", headers=ALICE).json()["items"][0]["id"] == room_id
    assert client.patch(endpoint, headers=ALICE, json={"room_type": "garden"}).json()["room_type"] == "garden"
    error(client.patch(endpoint, headers=ALICE, json={"home_id": other}), 422, "invalid_request")
    error(client.get(f"/api/homes/{other}/rooms/{room_id}", headers=ALICE), 404, "room_not_found")
    error(client.get(f"/api/homes/{main}/rooms", headers=BOB), 404, "home_not_found")
    error(client.delete(endpoint, headers=BOB), 404, "home_not_found")
    assert client.delete(endpoint, headers=ALICE).status_code == 204
    error(client.get(endpoint, headers=ALICE), 404, "room_not_found")
    room_id = room(client, main)
    assert client.delete(f"/api/homes/{main}", headers=ALICE).status_code == 204
    error(client.get(f"/api/homes/{main}/rooms/{room_id}", headers=ALICE), 404, "home_not_found")


@pytest.mark.parametrize(
    ("field", "value"),
    [("latitude", 91), ("longitude", -181), ("accuracy_meters", -1), ("latitude", "10"), ("longitude", True)],
)
def test_location_validates_strict_finite_numeric_ranges(local_api, field, value):
    client, _, _ = local_api
    endpoint = f"/api/homes/{home(client)['id']}/location"
    error(client.put(endpoint, headers=ALICE, json=COORDINATES | {field: value}), 422, "invalid_request")


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_location_never_echoes_nonfinite_or_unexpected_private_input(local_api, value):
    client, _, _ = local_api
    endpoint = f"/api/homes/{home(client)['id']}/location"
    response = client.put(
        endpoint, headers=ALICE | {"Content-Type": "application/json"},
        content='{"latitude":' + value + ',"longitude":4,"source":"gps","private_input":"must not echo"}',
    )
    error(response, 422, "invalid_request")


def test_location_deletion_revocation_and_archiving(local_api):
    client, repository, _ = local_api
    main, other = home(client)["id"], home(client)["id"]
    endpoint = f"/api/homes/{main}/location"
    second = f"/api/homes/{other}/location"
    error(client.put(endpoint, headers=ALICE, json=COORDINATES), 403, "consent_required")
    consent(client, "location_processing")
    body = COORDINATES | {"captured_at": "2026-01-01T12:00:00-05:00"}
    location = client.put(endpoint, headers=ALICE, json=body).json()
    assert location == COORDINATES | {"district_code": None, "district_status": "pending", "captured_at": "2026-01-01T17:00:00Z"}
    assert client.get(endpoint, headers=ALICE).json() == location
    error(client.get(endpoint, headers=BOB), 404, "home_not_found")
    assert "latitude" not in client.get(f"/api/homes/{main}", headers=ALICE).json()
    assert client.delete(endpoint, headers=ALICE).status_code == 204
    error(client.get(endpoint, headers=ALICE), 404, "location_not_found")
    assert client.put(endpoint, headers=ALICE, json=COORDINATES).status_code == 200
    assert client.put(second, headers=ALICE, json=COORDINATES).status_code == 200
    consent(client, "image_analysis")
    revoked = consent(client, "location_processing", False)
    assert revoked["revoked_at"] and revoked["granted_at"]
    assert consent(client, "location_processing", False) == revoked
    assert "users/alice/private_locations/current" not in repository.documents
    error(client.get(second, headers=ALICE), 403, "consent_required")
    assert inspect_home(client, main).status_code == 201
    consent(client, "location_processing")
    assert client.put(endpoint, headers=ALICE, json=COORDINATES).status_code == 200
    assert client.delete(f"/api/homes/{main}", headers=ALICE).status_code == 204
    assert "users/alice/private_locations/current" not in repository.documents


@pytest.mark.parametrize(
    ("mode", "purpose"), [("images", "image_analysis"), ("video", "video_analysis"), ("live", "live_camera_analysis")]
)
def test_inspection_modes_require_independent_consent(local_api, mode, purpose):
    client, _, _ = local_api
    parent = home(client)["id"]
    consent(client, "location_processing")
    error(inspect_home(client, parent, mode=mode), 403, "consent_required")
    record = consent(client, purpose)
    assert consent(client, purpose) == record
    items = client.get("/api/users/me/consents", headers=ALICE).json()
    assert items["current_notice_version"] == "mvp-1"
    assert {item["purpose"] for item in items["items"]} == {"location_processing", purpose}
    assert client.get("/api/users/me/consents", headers=BOB).json()["items"] == []
    response = inspect_home(client, parent, mode=mode)
    assert response.status_code == 201
    assert response.json()["status"] == "created" and response.json()["findings_count"] == 0
    assert "grant_id" not in response.json()


def test_inspection_ownership_transitions_and_immutable_results(local_api):
    client, _, _ = local_api
    parent, other = home(client)["id"], home(client, BOB)["id"]
    foreign_room = room(client, other, BOB)
    own_room = room(client, parent)
    consent(client, "image_analysis")
    error(inspect_home(client, other), 404, "home_not_found")
    error(inspect_home(client, parent, room_id=foreign_room), 404, "room_not_found")
    result = inspect_home(client, parent, room_id=own_room).json()
    endpoint = f"/api/inspections/{result['id']}"
    error(client.get(endpoint, headers=BOB), 404, "inspection_not_found")
    assert client.get("/api/inspections", headers=BOB).json()["items"] == []
    assert client.get("/api/inspections", headers=ALICE).json()["items"] == [result]
    error(client.post(f"{endpoint}/cancel", headers=BOB), 404, "inspection_not_found")
    error(client.post(f"{endpoint}/start", headers=BOB), 404, "inspection_not_found")
    error(client.post(f"{endpoint}/start", headers=ALICE, json={"findings_count": 999}), 422, "invalid_request")
    # 0.4.0: la ruta existe; completar desde "created" es una transición inválida.
    error(client.post(f"{endpoint}/complete", headers=ALICE), 409, "invalid_inspection_transition")
    error(client.post("/api/inspections", headers=ALICE, json={"home_id": parent, "mode": "images", "findings_count": 999}), 422, "invalid_request")
    started = client.post(f"{endpoint}/start", headers=ALICE).json()
    assert started["status"] == "in_progress" and started["started_at"] and started["completed_at"] is None
    error(client.post(f"{endpoint}/start", headers=ALICE), 409, "invalid_inspection_transition")
    assert client.post(f"{endpoint}/cancel", headers=ALICE).json()["status"] == "cancelled"
    error(client.post(f"{endpoint}/start", headers=ALICE), 409, "invalid_inspection_transition")
    error(client.post(f"{endpoint}/cancel", headers=ALICE), 409, "invalid_inspection_transition")


def test_revocation_blocks_start_and_regrant_does_not_resume_old_work(local_api):
    client, _, _ = local_api
    parent = home(client)["id"]
    grant = "/api/users/me/consents/image_analysis"
    error(client.put(grant, headers=ALICE, json={"granted": True, "notice_version": "old"}), 409, "notice_version_mismatch")
    consent(client, "image_analysis")
    endpoint = f"/api/inspections/{inspect_home(client, parent).json()['id']}"
    consent(client, "image_analysis", False)
    error(client.post(f"{endpoint}/start", headers=ALICE), 403, "consent_required")
    consent(client, "image_analysis")
    error(client.post(f"{endpoint}/start", headers=ALICE), 403, "consent_changed")
    assert client.post(f"{endpoint}/cancel", headers=ALICE).json()["status"] == "cancelled"


def test_active_processing_guard_checks_revocation_and_archived_rooms(local_api):
    from app.core.errors import api_error
    from app.modules.inspections.service import InspectionService

    client, repository, _ = local_api
    parent = home(client)["id"]
    child = room(client, parent)
    service = InspectionService(repository, "alice", "mvp-1")
    consent(client, "image_analysis")
    inspection_id = inspect_home(client, parent, room_id=child).json()["id"]
    assert client.post(f"/api/inspections/{inspection_id}/start", headers=ALICE).status_code == 200

    async def check():
        await repository.atomic(lambda transaction: service.require_processing(transaction, inspection_id))

    client.portal.call(check)
    consent(client, "image_analysis", False)
    with pytest.raises(type(api_error(403, "consent_required"))) as revoked:
        client.portal.call(check)
    assert revoked.value.detail == {"code": "consent_required"}
    consent(client, "image_analysis")
    second_id = inspect_home(client, parent, room_id=child).json()["id"]
    assert client.post(f"/api/inspections/{second_id}/start", headers=ALICE).status_code == 200
    inspection_id = second_id
    assert client.delete(f"/api/homes/{parent}/rooms/{child}", headers=ALICE).status_code == 204
    with pytest.raises(type(api_error(404, "room_not_found"))) as archived:
        client.portal.call(check)
    assert archived.value.detail == {"code": "room_not_found"}


def test_published_openapi_contract_and_cors(local_api):
    client, _, _ = local_api
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    operations = [operation for path, methods in paths.items() if path.startswith("/api/") for operation in methods.values()]
    assert len(operations) == 30  # 23 Bloque 02 + complete + 3 orientación/distritos + analyze, verify, live
    assert all({"FirebaseIDToken": []} in operation["security"] for operation in operations)
    assert all("422" in operation["responses"] for operation in operations)
    assert client.get("/docs").status_code == 200
    response = client.options(
        "/api/homes", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST",
                               "Access-Control-Request-Headers": "Authorization, Content-Type"}
    )
    assert response.status_code == 200


def test_firestore_unavailable_in_production_adapter(monkeypatch):
    async_document = SimpleNamespace(get=AsyncMock(side_effect=ServiceUnavailable("synthetic private value")))
    firestore = SimpleNamespace(document=Mock(return_value=async_document))
    monkeypatch.setattr(FirebaseRuntime, "get_firestore_client", lambda self: firestore)
    monkeypatch.setattr(FirebaseRuntime, "get_auth_app", lambda self: object())
    monkeypatch.setattr(auth, "verify_id_token", Mock(return_value={"uid": "alice"}))
    with TestClient(create_app(Settings(_env_file=None, firebase_enabled=False))) as client:
        error(client.get("/api/users/me", headers=ALICE), 503, "firestore_unavailable")
    async_document.get.assert_awaited_once_with(transaction=None, retry=None, timeout=5.0)
