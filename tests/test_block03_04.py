"""Bloques 03 y 04: análisis de fotos, verificación, completar inspecciones, Gemini Live, distritos y emulador.

Todas las pruebas usan dobles: la suite nunca llama a Gemini ni a Firebase reales.
Las imágenes se generan en memoria y son sintéticas.
"""

import asyncio
import base64
import json
import logging
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from firebase_admin import auth
from PIL import Image
from pydantic import ValidationError

from app.api.dependencies import get_repository
from app.core.config import Settings
from app.core.firebase import FirebaseRuntime
from app.infrastructure.gemini.client import GeminiClient, GeminiUnavailableError, LiveToken
from app.main import create_app
from app.modules.guidance.stats import load_stats
from tests.test_block02 import ALICE, BOB, MemoryRepository, consent, error, home, inspect_home

KNOWN_UBIGEO = next(iter(load_stats()["districts"]))
GOOD_OUTPUT = {
    "findings": [
        {"object": "Florero", "status": "uncertain", "explanation": "Se ve lejos."},
        {"object": "Balde azul", "status": "with_water", "explanation": "Tiene agua y no tiene tapa.",
         "box": [330, 120, 980, 560]},
        {"object": "Llanta", "status": "uncovered", "explanation": "Puede juntar agua de lluvia."},
    ],
    "summary": "Hay un balde con agua que puede ser criadero del zancudo.",
}


def image_bytes(fmt: str = "JPEG", exif: bool = False, size: tuple[int, int] = (64, 48)) -> bytes:
    picture = Image.new("RGB", size, (30, 120, 200))
    output = BytesIO()
    if exif:
        metadata = Image.Exif()
        metadata[0x010F] = "CamaraSintetica"  # Make
        metadata[0x8825] = {2: (12, 3, 0), 4: (77, 1, 0)}  # GPSInfo sintético
        picture.save(output, format=fmt, exif=metadata)
    else:
        picture.save(output, format=fmt)
    return output.getvalue()


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


class FakeGemini:
    def __init__(self, replies: list[object] | None = None) -> None:
        self.replies = list(replies or [json.dumps(GOOD_OUTPUT)])
        self.calls: list[dict] = []
        self.tokens: list[dict] = []
        self.token_error = False

    async def generate_json(self, model, prompt, images, schema):
        self.calls.append({"model": model, "prompt": prompt, "images": list(images), "schema": schema})
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def create_live_token(self, model, live_config, expire_time, new_session_expire_time):
        self.tokens.append({"model": model, "config": live_config, "expire": expire_time,
                            "new_session": new_session_expire_time})
        if self.token_error:
            raise GeminiUnavailableError
        return LiveToken(name="auth_tokens/sintetico-123", expires_at=expire_time)


@pytest.fixture
def make_api(monkeypatch: pytest.MonkeyPatch):
    clients: list[TestClient] = []

    def build(gemini: FakeGemini | None = None, **overrides) -> tuple[TestClient, MemoryRepository]:
        application = create_app(Settings(_env_file=None, firebase_enabled=False, **overrides))
        application.state.gemini = gemini
        repository = MemoryRepository()
        firebase_app = object()
        monkeypatch.setattr(FirebaseRuntime, "get_auth_app", lambda self: firebase_app)
        monkeypatch.setattr(auth, "verify_id_token",
                            lambda token, *, app, check_revoked: {"uid": token.split(".")[1]})
        application.dependency_overrides[get_repository] = lambda: repository
        client = TestClient(application)
        client.__enter__()
        clients.append(client)
        return client, repository

    yield build
    for client in clients:
        client.__exit__(None, None, None)


def started_inspection(client: TestClient, mode: str = "images", headers=ALICE) -> str:
    purpose = {"images": "image_analysis", "live": "live_camera_analysis"}[mode]
    consent(client, purpose, headers=headers)
    created = inspect_home(client, home(client, headers)["id"], mode=mode, headers=headers).json()
    assert client.post(f"/api/inspections/{created['id']}/start", headers=headers).status_code == 200
    return created["id"]


def analyze(client, inspection_id, data=None, mime="image/jpeg", context="inspection", headers=ALICE):
    body = {"image_base64": b64(data if data is not None else image_bytes()), "mime_type": mime, "context": context}
    return client.post(f"/api/inspections/{inspection_id}/analyze", headers=headers, json=body)


def repository_text(repository: MemoryRepository) -> str:
    return json.dumps(repository.documents, default=str)


# --- 1. Análisis de fotos ---------------------------------------------------------------------


def test_analyze_with_fake_gemini_ranks_validates_and_persists_only_report(make_api) -> None:
    gemini = FakeGemini()
    client, repository = make_api(gemini, gemini_private_media_allowed=True)
    inspection_id = started_inspection(client)
    photo = image_bytes()
    response = analyze(client, inspection_id, photo)
    assert response.status_code == 200
    body = response.json()
    assert [finding["status"] for finding in body["findings"]] == ["with_water", "uncovered", "uncertain"]
    assert [finding["id"] for finding in body["findings"]] == ["f1", "f2", "f3"]
    assert body["model"] == "gemini-3.8-flash" and body["ai_generated"] is True
    call = gemini.calls[0]
    assert call["schema"]["required"] == ["findings", "summary"] and len(call["images"]) == 1
    assert "Nunca afirmes ver larvas" in call["prompt"]
    stored = client.get(f"/api/inspections/{inspection_id}", headers=ALICE).json()
    assert stored["findings_count"] == 3 and stored["latest_report"]["summary"] == body["summary"]
    reports = [key for key in repository.documents if "/reports/" in key]
    assert len(reports) == 1
    text = repository_text(repository)
    assert b64(photo)[:40] not in text and b64(call["images"][0])[:40] not in text
    assert "image_base64" not in text


def test_analyze_flood_context_and_truncates_to_six(make_api) -> None:
    many = {"findings": [{"object": f"Charco {index}", "status": "with_water", "explanation": "Agua estancada."}
                         for index in range(9)], "summary": "Quedó agua estancada tras la lluvia."}
    gemini = FakeGemini([json.dumps(many)])
    client, _ = make_api(gemini, gemini_private_media_allowed=True)
    body = analyze(client, started_inspection(client), context="flood").json()
    assert len(body["findings"]) == 6
    assert "canaletas" in gemini.calls[0]["prompt"]


def test_image_is_reencoded_without_exif(make_api) -> None:
    gemini = FakeGemini()
    client, _ = make_api(gemini, gemini_private_media_allowed=True)
    original = image_bytes(exif=True)
    assert Image.open(BytesIO(original)).getexif()
    assert analyze(client, started_inspection(client), original).status_code == 200
    sent = gemini.calls[0]["images"][0]
    with Image.open(BytesIO(sent)) as clean:
        assert clean.format == "JPEG" and not clean.getexif() and "icc_profile" not in clean.info
    assert b"CamaraSintetica" not in sent


@pytest.mark.parametrize(
    ("data", "mime", "status", "code"),
    [
        (image_bytes("PNG"), "image/jpeg", 415, "unsupported_media"),
        (b"esto no es una imagen pero es largo", "image/png", 415, "unsupported_media"),
        (image_bytes("GIF"), "image/jpeg", 415, "unsupported_media"),
        (image_bytes(size=(1200, 1200)) + b"\0" * 6000, "image/jpeg", 413, "image_too_large"),
    ],
)
def test_media_validation(make_api, data, mime, status, code) -> None:
    gemini = FakeGemini()
    client, _ = make_api(gemini, gemini_private_media_allowed=True, gemini_max_image_bytes=4096,
                         gemini_max_total_image_bytes=8192)
    error(analyze(client, started_inspection(client), data, mime), status, code)
    assert gemini.calls == []


def test_invalid_base64_and_unknown_mime(make_api) -> None:
    client, _ = make_api(FakeGemini(), gemini_private_media_allowed=True)
    inspection_id = started_inspection(client)
    endpoint = f"/api/inspections/{inspection_id}/analyze"
    response = client.post(endpoint, headers=ALICE, json={"image_base64": "%%%no-base64%%%%%%", "mime_type": "image/jpeg"})
    error(response, 415, "unsupported_media")
    response = client.post(endpoint, headers=ALICE, json={"image_base64": b64(image_bytes()), "mime_type": "image/gif"})
    error(response, 422, "invalid_request")
    response = client.post(endpoint, headers=ALICE, json={"image_base64": b64(image_bytes()), "mime_type": "image/jpeg",
                                                          "owner_uid": "bob"})
    error(response, 422, "invalid_request")


def test_retry_then_success_and_failures(make_api) -> None:
    gemini = FakeGemini(["no es json", json.dumps({"findings": "x"}), json.dumps(GOOD_OUTPUT)])
    client, _ = make_api(gemini, gemini_private_media_allowed=True, gemini_max_retries=2)
    assert analyze(client, started_inspection(client)).status_code == 200
    assert len(gemini.calls) == 3

    failing = FakeGemini([GeminiUnavailableError()])
    client, repository = make_api(failing, gemini_private_media_allowed=True, gemini_max_retries=1)
    inspection_id = started_inspection(client)
    error(analyze(client, inspection_id), 502, "analysis_failed")
    assert len(failing.calls) == 2
    assert not [key for key in repository.documents if "/reports/" in key]


@pytest.mark.parametrize(
    "summary",
    [
        "Toma paracetamol si tienes fiebre.",
        "Se ven larvas en el balde.",
        "Hay muchos zancudos en el agua.",
        "Más información en https://example.invalid",
        "Esto parece un diagnóstico de dengue.",
    ],
)
def test_unsafe_output_is_rejected(make_api, summary) -> None:
    gemini = FakeGemini([json.dumps({"findings": [], "summary": summary})])
    client, _ = make_api(gemini, gemini_private_media_allowed=True, gemini_max_retries=1)
    error(analyze(client, started_inspection(client)), 502, "analysis_failed")
    assert len(gemini.calls) == 2


def test_media_disabled_and_demo_mode(make_api) -> None:
    gemini = FakeGemini()
    client, _ = make_api(gemini)
    error(analyze(client, started_inspection(client)), 503, "media_processing_disabled")
    client, _ = make_api(None, gemini_private_media_allowed=True)
    error(analyze(client, started_inspection(client)), 503, "media_processing_disabled")
    assert gemini.calls == []

    client, repository = make_api(None, gemini_demo_mode=True)
    inspection_id = started_inspection(client)
    body = analyze(client, inspection_id).json()
    assert body["model"] == "demo" and body["ai_generated"] is False and body["findings"][0]["id"] == "f1"
    flood = analyze(client, inspection_id, context="flood").json()
    assert "lluvia" in flood["summary"]
    assert client.get(f"/api/inspections/{inspection_id}", headers=ALICE).json()["findings_count"] == 4


def test_analysis_authorization_rules(make_api) -> None:
    gemini = FakeGemini()
    client, _ = make_api(gemini, gemini_private_media_allowed=True)
    inspection_id = started_inspection(client)
    error(analyze(client, inspection_id, headers=BOB), 404, "inspection_not_found")

    created = inspect_home(client, home(client)["id"]).json()
    error(analyze(client, created["id"]), 409, "invalid_inspection_transition")

    live_id = started_inspection(client, "live")
    error(analyze(client, live_id), 409, "invalid_inspection_mode")

    consent(client, "image_analysis")  # mismo otorgamiento: sigue vigente
    assert analyze(client, inspection_id).status_code == 200
    consent(client, "image_analysis", granted=False)
    error(analyze(client, inspection_id), 403, "consent_required")
    consent(client, "image_analysis")
    error(analyze(client, inspection_id), 403, "consent_changed")


def test_analysis_logs_exclude_media(make_api, caplog: pytest.LogCaptureFixture) -> None:
    gemini = FakeGemini(["no json"])
    client, _ = make_api(gemini, gemini_private_media_allowed=True, gemini_max_retries=0)
    photo = image_bytes()
    with caplog.at_level(logging.DEBUG):
        analyze(client, started_inspection(client), photo)
    assert b64(photo)[:40] not in caplog.text


# --- 2. Verificación --------------------------------------------------------------------------


def verify(client, inspection_id, before=None, after=None):
    body = {"before_image_base64": b64(before or image_bytes()), "after_image_base64": b64(after or image_bytes()),
            "mime_type": "image/jpeg"}
    return client.post(f"/api/inspections/{inspection_id}/verify", headers=ALICE, json=body)


def test_verify_sends_both_images_once_with_previous_findings(make_api) -> None:
    reply = {"result": "corrected", "findings": [], "summary": "Ya no se ve agua en el balde."}
    gemini = FakeGemini([json.dumps(GOOD_OUTPUT), json.dumps(reply)])
    client, repository = make_api(gemini, gemini_private_media_allowed=True)
    inspection_id = started_inspection(client)
    analyze(client, inspection_id)
    body = verify(client, inspection_id).json()
    assert body["result"] == "corrected" and body["findings"] == [] and body["ai_generated"] is True
    call = gemini.calls[1]
    assert len(call["images"]) == 2 and "Balde azul" in call["prompt"]
    assert call["schema"]["required"] == ["result", "findings", "summary"]
    kinds = sorted(document["kind"] for key, document in repository.documents.items() if "/reports/" in key)
    assert kinds == ["analysis", "verification"]
    assert client.get(f"/api/inspections/{inspection_id}", headers=ALICE).json()["findings_count"] == 3


def test_verify_never_confirms_with_visible_risk(make_api) -> None:
    reply = {"result": "corrected", "findings": [{"object": "Balde", "status": "uncertain", "explanation": "No se ve bien."}],
             "summary": "Parece que está mejor."}
    client, _ = make_api(FakeGemini([json.dumps(reply)]), gemini_private_media_allowed=True)
    assert verify(client, started_inspection(client)).json()["result"] == "needs_review"


def test_verify_limits_demo_and_gate(make_api) -> None:
    client, _ = make_api(FakeGemini(), gemini_private_media_allowed=True, gemini_max_image_bytes=4096,
                         gemini_max_total_image_bytes=4096)
    big = image_bytes(size=(40, 40))
    error(verify(client, started_inspection(client), big + b"\0" * 2500, big + b"\0" * 2500), 413, "image_too_large")
    client, _ = make_api(None)
    error(verify(client, started_inspection(client)), 503, "media_processing_disabled")
    client, _ = make_api(None, gemini_demo_mode=True)
    body = verify(client, started_inspection(client)).json()
    assert body["model"] == "demo" and body["result"] == "corrected"


# --- 3. Completar inspecciones ----------------------------------------------------------------


def test_complete_inspection(make_api) -> None:
    client, _ = make_api(None, gemini_demo_mode=True)
    inspection_id = started_inspection(client)
    endpoint = f"/api/inspections/{inspection_id}/complete"
    error(client.post(endpoint, headers=ALICE, json={"result": "maybe"}), 422, "invalid_request")
    error(client.post(endpoint, headers=BOB, json={}), 404, "inspection_not_found")
    analyze(client, inspection_id)
    body = client.post(endpoint, headers=ALICE, json={}).json()
    assert body["status"] == "completed" and body["completed_at"] and body["result"] == "pending_actions"
    error(client.post(endpoint, headers=ALICE), 409, "invalid_inspection_transition")
    error(analyze(client, inspection_id), 409, "invalid_inspection_transition")

    other = started_inspection(client)
    assert client.post(f"/api/inspections/{other}/complete", headers=ALICE).json()["result"] == "clean"
    third = started_inspection(client)
    explicit = client.post(f"/api/inspections/{third}/complete", headers=ALICE, json={"result": "pending_actions"})
    assert explicit.json()["result"] == "pending_actions"


# --- 4. Gemini Live ---------------------------------------------------------------------------


def test_live_session_token(make_api, caplog: pytest.LogCaptureFixture) -> None:
    gemini = FakeGemini()
    client, _ = make_api(gemini, gemini_live_model="gemini-4-live")
    inspection_id = started_inspection(client, "live")
    before = datetime.now(UTC)
    with caplog.at_level(logging.DEBUG):
        response = client.post("/api/live/session", headers=ALICE, json={"inspection_id": inspection_id})
    assert response.status_code == 200
    body = response.json()
    assert body == {"token": "auth_tokens/sintetico-123", "model": "gemini-4-live", "expires_at": body["expires_at"]}
    assert body["expires_at"].endswith("Z") and "sintetico-123" not in caplog.text
    request = gemini.tokens[0]
    assert timedelta(minutes=14) < request["expire"] - before <= timedelta(minutes=15, seconds=5)
    assert timedelta(seconds=50) < request["new_session"] - before <= timedelta(minutes=1, seconds=5)
    config = request["config"]
    assert config["response_modalities"] == ["AUDIO"] and config["output_audio_transcription"] == {}
    assert "session_resumption" not in config
    tool = config["tools"][0]["function_declarations"][0]
    assert tool["name"] == "reportar_criadero"
    assert tool["parameters"]["properties"]["estado"]["enum"] == ["con_agua", "destapado", "incierto", "sin_riesgo"]
    assert "Nunca hables de medicamentos" in config["system_instruction"]


def test_live_session_errors(make_api) -> None:
    gemini = FakeGemini()
    client, _ = make_api(gemini)
    live_id = started_inspection(client, "live")
    images_id = started_inspection(client)
    endpoint = "/api/live/session"
    error(client.post(endpoint, headers=BOB, json={"inspection_id": live_id}), 404, "inspection_not_found")
    error(client.post(endpoint, headers=ALICE, json={"inspection_id": images_id}), 409, "invalid_inspection_mode")
    error(client.post(endpoint, headers=ALICE, json={"inspection_id": "xyz"}), 422, "invalid_request")
    created = inspect_home(client, home(client)["id"], mode="live").json()
    error(client.post(endpoint, headers=ALICE, json={"inspection_id": created["id"]}), 409,
          "invalid_inspection_transition")
    gemini.token_error = True
    error(client.post(endpoint, headers=ALICE, json={"inspection_id": live_id}), 503, "live_unavailable")
    consent(client, "live_camera_analysis", granted=False)
    error(client.post(endpoint, headers=ALICE, json={"inspection_id": live_id}), 403, "consent_required")
    client, _ = make_api(None)
    error(client.post(endpoint, headers=ALICE, json={"inspection_id": started_inspection(client, "live")}), 503,
          "live_unavailable")


# --- Adaptador del SDK (sin red) --------------------------------------------------------------


def gemini_client_with(fake_sdk: SimpleNamespace) -> GeminiClient:
    client = GeminiClient(Settings(_env_file=None, gemini_enabled=True, gemini_api_key="synthetic-key"))
    client._client = fake_sdk
    return client


def test_gemini_client_builds_structured_request_and_token_config() -> None:
    seen: dict = {}

    async def generate_content(*, model, contents, config):
        seen.update(model=model, contents=contents, config=config)
        return SimpleNamespace(text='{"findings": [], "summary": "ok"}')

    async def create(*, config):
        seen["token"] = config
        return SimpleNamespace(name="auth_tokens/sintetico")

    fake = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content),
                                               auth_tokens=SimpleNamespace(create=create)))
    client = gemini_client_with(fake)
    assert asyncio.run(client.generate_json("m", "prompt", [image_bytes()], {"type": "object"})) == (
        '{"findings": [], "summary": "ok"}'
    )
    assert seen["config"].response_mime_type == "application/json"
    assert seen["config"].response_json_schema == {"type": "object"}
    assert seen["contents"][0].inline_data.mime_type == "image/jpeg" and seen["contents"][-1] == "prompt"

    now = datetime.now(UTC)
    token = asyncio.run(client.create_live_token("gemini-4-live", {"response_modalities": ["AUDIO"]},
                                                 now + timedelta(minutes=15), now + timedelta(minutes=1)))
    assert token.name == "auth_tokens/sintetico"
    config = seen["token"]
    assert config["uses"] == 1 and config["lock_additional_fields"] == []
    assert config["live_connect_constraints"]["model"] == "gemini-4-live"
    assert "synthetic-key" not in repr(client.__dict__.get("_types"))


def test_gemini_client_hides_provider_errors(caplog: pytest.LogCaptureFixture) -> None:
    async def boom(**kwargs):
        raise RuntimeError("detalle privado del proveedor synthetic-key")

    fake = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=boom),
                                               auth_tokens=SimpleNamespace(create=boom)))
    client = gemini_client_with(fake)
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(GeminiUnavailableError) as raised:
            asyncio.run(client.generate_json("m", "p", [], {}))
        with pytest.raises(GeminiUnavailableError):
            now = datetime.now(UTC)
            asyncio.run(client.create_live_token("m", {}, now, now))
    assert "detalle privado" not in str(raised.value) and "synthetic-key" not in caplog.text


def test_gemini_settings() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, gemini_enabled=True)
    settings = Settings(_env_file=None, gemini_enabled=True, gemini_api_key="synthetic-key")
    assert "synthetic-key" not in repr(settings)
    shared = Settings(_env_file=None, guidance_model_enabled=True, gemini_api_key="synthetic-key")
    assert shared.guidance_key.get_secret_value() == "synthetic-key"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, gemini_max_image_bytes=8192, gemini_max_total_image_bytes=4096)


# --- 6. Distrito de la vivienda ---------------------------------------------------------------


def test_home_ubigeo_validation(make_api) -> None:
    client, _ = make_api(None)
    response = client.post("/api/homes", headers=ALICE,
                           json={"name": "Casa sintética", "housing_type": "house", "ubigeo": KNOWN_UBIGEO})
    assert response.status_code == 201
    created = response.json()
    assert created["district_code"] == KNOWN_UBIGEO and created["district_status"] == "resolved"
    for bad in ("999999", "12ab56", "1501"):
        error(client.post("/api/homes", headers=ALICE, json={"name": "Casa", "housing_type": "house", "ubigeo": bad}),
              422, "invalid_ubigeo")
    endpoint = f"/api/homes/{created['id']}"
    error(client.patch(endpoint, headers=ALICE, json={"ubigeo": "000000"}), 422, "invalid_ubigeo")
    cleared = client.patch(endpoint, headers=ALICE, json={"ubigeo": None}).json()
    assert cleared["district_code"] is None and cleared["district_status"] == "unresolved"
    plain = home(client)
    assert plain["district_code"] is None and plain["district_status"] == "unresolved"


def test_district_search(make_api) -> None:
    client, _ = make_api(None)
    results = client.get("/api/dengue/districts", headers=ALICE, params={"query": "piura"}).json()
    assert 0 < len(results) <= 20
    assert set(results[0]) == {"ubigeo", "district", "province", "department"}
    assert results[0]["district"] == "PIURA"
    accents = client.get("/api/dengue/districts", headers=ALICE, params={"query": "Túmbes"}).json()
    assert accents and all("TUMBES" in f"{item['district']} {item['province']} {item['department']}" for item in accents)
    error(client.get("/api/dengue/districts", headers=ALICE, params={"query": "p"}), 422, "invalid_request")
    error(client.get("/api/dengue/districts", params={"query": "piura"}), 401, "authentication_required")


# --- 7. Emulador de Auth ----------------------------------------------------------------------


def emulator_settings(**overrides) -> Settings:
    values = {"firebase_enabled": True, "firebase_project_id": "demo-rikuy",
              "firestore_emulator_host": "127.0.0.1:8080", "firebase_auth_emulator_host": "127.0.0.1:9099"}
    return Settings(_env_file=None, **{**values, **overrides})


def test_unsigned_emulator_tokens_only_with_emulator(monkeypatch: pytest.MonkeyPatch) -> None:
    unsigned = {"Authorization": "Bearer eyJhbGciOiJub25lIn0.eyJ1aWQiOiJhbGljZSJ9."}
    monkeypatch.setattr(auth, "verify_id_token", lambda token, *, app, check_revoked: {"uid": "alice"})
    monkeypatch.setattr(FirebaseRuntime, "get_auth_app", lambda self: object())

    async def no_network(self) -> None:
        return None

    monkeypatch.setattr(FirebaseRuntime, "initialize", no_network)
    application = create_app(emulator_settings())
    application.dependency_overrides[get_repository] = lambda: MemoryRepository()
    with TestClient(application) as client:
        assert client.get("/api/homes", headers=unsigned).status_code == 200

    for settings in (Settings(_env_file=None, firebase_enabled=False),
                     Settings(_env_file=None, app_env="production", firebase_enabled=False)):
        with TestClient(create_app(settings)) as client:
            error(client.get("/api/homes", headers=unsigned), 401, "invalid_token")


def test_auth_emulator_configuration_is_restricted() -> None:
    with pytest.raises(ValidationError):
        emulator_settings(app_env="production")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, firebase_auth_emulator_host="127.0.0.1:9099")
    with pytest.raises(ValidationError):
        emulator_settings(firebase_auth_emulator_host="10.0.0.5:9099")


def test_runtime_auth_app_with_emulator(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.firebase import FirebaseInitializationError

    runtime = FirebaseRuntime(emulator_settings())
    marker = object()
    runtime._resources = SimpleNamespace(app=marker)
    monkeypatch.delenv("FIREBASE_AUTH_EMULATOR_HOST", raising=False)
    with pytest.raises(FirebaseInitializationError):
        runtime.get_auth_app()
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    assert runtime.get_auth_app() is marker


def test_body_size_limits_before_reading(make_api) -> None:
    client, _ = make_api(FakeGemini(), gemini_private_media_allowed=True, gemini_max_image_bytes=4096,
                         gemini_max_total_image_bytes=4096)
    inspection_id = started_inspection(client)
    oversized = "A" * 80_000
    response = client.post(f"/api/inspections/{inspection_id}/analyze", headers=ALICE,
                           json={"image_base64": oversized, "mime_type": "image/jpeg"})
    error(response, 413, "image_too_large")
    response = client.post("/api/homes", headers=ALICE, content=b"{" + b" " * 1_100_000 + b"}",
                           )
    error(response, 413, "payload_too_large")
