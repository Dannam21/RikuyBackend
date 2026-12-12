import asyncio
import json
from contextlib import asynccontextmanager
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import av
import httpx2
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from google.genai import errors, types
from PIL import Image
from pydantic import ValidationError

from app.ai.client import GeminiRuntime
from app.ai.demo import demo_sample
from app.ai.knowledge import DATA, Knowledge
from app.ai.media import prepare_image, prepare_video
from app.ai.response_validator import validate_report
from app.core.config import Settings
from app.core.errors import api_error
from app.main import create_app
from app.modules.inspections.analysis import InspectionAnalysis
from tests.test_block02 import ALICE, BOB, MISSING_ID, consent, error, home, inspect_home, local_api

ROW = {
    "classification": "potential_breeding_site", "category": "bucket", "evidence": "visible_water",
    "region": "center", "image_index": 0, "timestamp_seconds": None, "knowledge_id": "wash_cover_storage",
}


def report(*rows, limitations=None):
    return json.dumps({"findings": rows, "limitations": limitations or []})


def provider_response(text):
    return types.GenerateContentResponse(candidates=[types.Candidate(
        finish_reason="STOP", content=types.Content(parts=[types.Part(text=text)]),
    )])


@pytest.fixture
def multimodal(local_api):
    client, repository, verifier = local_api
    runtime = GeminiRuntime(Settings(
        _env_file=None, gemini_enabled=True, gemini_demo_mode=True, gemini_api_key="synthetic-local-key",
        gemini_max_retries=0,
    ))
    runtime.knowledge = Knowledge()
    sdk = AsyncMock(return_value=provider_response(report(ROW)))
    runtime.client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=sdk)))
    client.app.state.gemini = runtime
    return client, repository, verifier, runtime, sdk


def inspection(client, mode="images"):
    parent = home(client)["id"]
    consent(client, {"images": "image_analysis", "video": "video_analysis"}[mode])
    result = inspect_home(client, parent, mode=mode)
    assert result.status_code == 201
    return result.json()["id"]


def post_media(client, inspection_id, *, mode="images", headers=ALICE, files=None):
    sample_name = "photo" if mode == "images" else "video"
    sample = demo_sample(sample_name)
    return client.post(
        f"/api/inspections/{inspection_id}/analyze/{mode}", headers=headers,
        files=files if files is not None else [(mode, ("ignored", sample.data, sample.mime_type))],
    )


def test_models_and_private_configuration():
    settings = Settings(_env_file=None)
    assert settings.gemini_model_image == settings.gemini_model_video == "gemini-3.8-flash"
    assert settings.gemini_live_model == "gemini-4-live"
    assert GeminiRuntime(settings).status() == "disabled"
    configured = Settings(_env_file=None, gemini_enabled=True, gemini_api_key="synthetic-local-key")
    assert "synthetic-local-key" not in repr(configured)
    assert configured.gemini_api_key.get_secret_value() == "synthetic-local-key"
    for fields in (
        {"gemini_private_media_allowed": True}, {"gemini_demo_mode": True, "app_env": "production"},
        {"gemini_max_images_per_request": 6}, {"gemini_max_video_bytes": 16 * 1024**2},
        {"gemini_model_image": "bad/model"}, {"gemini_timeout_seconds": 0},
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **fields)


def test_ready_and_app_keep_running_when_key_is_missing():
    with TestClient(create_app(Settings(_env_file=None, firebase_enabled=False, gemini_enabled=True))) as client:
        response = client.get("/ready")
        assert response.status_code == 503
        assert response.json()["dependencies"] == {"firestore": "disabled", "gemini": "unavailable"}
        assert client.get("/health").status_code == 200
        assert client.get("/docs").status_code == 200
    runtime = GeminiRuntime(Settings(_env_file=None, gemini_enabled=True))
    with pytest.raises(HTTPException) as missing:
        runtime.require_client()
    assert missing.value.detail == {"code": "gemini_key_missing"}


def test_full_image_flow_with_all_classifications_and_owned_results(multimodal):
    client, repository, _, _, sdk = multimodal
    iid = inspection(client)
    sdk.return_value = provider_response(report(
        ROW, ROW,
        ROW | {"category": "tire", "classification": "needs_review", "evidence": "interior_hidden",
               "knowledge_id": "remove_unused_objects", "region": "top_right"},
        ROW | {"category": "covered_container", "classification": "no_visible_risk", "evidence": "appears_covered",
               "image_index": 1},
        ROW | {"category": "other", "classification": "insufficient_evidence", "evidence": "dark",
               "knowledge_id": None, "region": None, "image_index": 1},
        limitations=["dark"],
    ))
    files = [("images", ("arbitrary.exe", demo_sample(name).data, "application/octet-stream"))
             for name in ("photo", "alternate")]
    assert client.post(f"/api/inspections/{iid}/start", headers=ALICE).status_code == 200
    result = post_media(client, iid, files=files)
    assert result.status_code == 200, result.text
    summary = result.json()
    assert summary["status"] == "completed" and summary["total_findings"] == 4
    assert all(summary[key] == 1 for key in (
        "potential_breeding_sites_count", "needs_review_count", "no_visible_risk_count", "insufficient_evidence_count",
    ))
    assert client.get(f"/api/inspections/{iid}/summary", headers=ALICE).json() == summary
    error(client.get(f"/api/inspections/{iid}/summary", headers=BOB), 404, "inspection_not_found")
    pages = client.get(f"/api/inspections/{iid}/detections?limit=1", headers=ALICE).json()
    detection = pages["items"][0]
    assert pages["next_cursor"] == detection["id"]
    assert client.get(f"/api/inspections/{iid}/detections/{detection['id']}", headers=ALICE).json() == detection
    error(client.get(f"/api/inspections/{iid}/detections/{detection['id']}", headers=BOB), 404, "inspection_not_found")
    assert client.get(f"/api/inspections/{iid}", headers=ALICE).json()["findings_count"] == 4
    error(post_media(client, iid), 409, "inspection_already_processed")
    sdk.assert_awaited_once()
    outgoing = sdk.call_args.kwargs
    assert all(part.inline_data.mime_type == "image/jpeg" for part in outgoing["contents"][1:])
    assert iid not in outgoing["contents"][0].text and "synthetic-local-key" not in outgoing["contents"][0].text
    saved = [item for path, item in repository.documents.items() if "/detections/" in path]
    assert len(saved) == 4 and all("grant_id" not in item and "media" not in item for item in saved)
    assert all(isinstance(value, (str, int, float, list, dict)) or value is None
               for item in saved for key, value in item.items() if key != "created_at")


def test_video_flow_keeps_approximate_timestamps_and_removes_similar_events(multimodal):
    client, _, _, _, sdk = multimodal
    iid = inspection(client, "video")
    row = ROW | {"image_index": None, "timestamp_seconds": 0.25}
    sdk.return_value = provider_response(report(
        row, row | {"timestamp_seconds": 0.75}, row | {"timestamp_seconds": 1.5, "region": "top_right"},
        row | {"timestamp_seconds": None},
    ))
    response = post_media(client, iid, mode="video")
    assert response.status_code == 200, response.text
    summary = response.json()
    assert summary["total_findings"] == 3
    findings = summary["priority_observations"]
    assert {item["timestamp_seconds"] for item in findings} == {0.25, 1.5, None}
    assert all(item["timestamp_is_approximate"] is (item["timestamp_seconds"] is not None) for item in findings)
    video = sdk.call_args.kwargs["contents"][1].inline_data
    with av.open(BytesIO(video.data)) as media:
        assert len(media.streams.audio) == 0 and len(media.streams.video) == 1


def test_rejects_auth_scope_wrong_mode_and_revocation(multimodal):
    client, repository, verifier, _, sdk = multimodal
    iid = inspection(client)
    error(post_media(client, iid, headers={}), 401, "authentication_required")
    from firebase_admin import auth

    verifier.side_effect = auth.InvalidIdTokenError("synthetic private marker")
    error(post_media(client, iid), 401, "invalid_token")
    verifier.side_effect = lambda token, **kwargs: {"uid": token.split(".")[1]}
    error(post_media(client, iid, headers=BOB), 404, "inspection_not_found")
    error(post_media(client, iid, mode="video"), 409, "inspection_mode_mismatch")
    path = f"inspections/{iid}"
    stored_home = repository.documents[path]["home_id"]
    repository.documents[path]["home_id"] = MISSING_ID
    error(post_media(client, iid), 404, "home_not_found")
    repository.documents[path]["home_id"] = stored_home
    consent(client, "image_analysis", False)
    error(post_media(client, iid), 403, "consent_required")
    assert client.post(f"/api/inspections/{iid}/cancel", headers=ALICE).status_code == 200
    error(post_media(client, iid), 409, "inspection_cancelled")
    sdk.assert_not_called()


def test_demo_is_server_controlled_and_no_unapproved_bytes_reach_provider(multimodal):
    client, _, _, runtime, sdk = multimodal
    iid = inspection(client)
    route = f"/api/inspections/{iid}/analyze/images"
    response = client.get("/api/ai/demo/photo", headers=ALICE)
    assert response.content == demo_sample("photo").data and response.headers["cache-control"] == "no-store"
    error(client.post(route, headers=ALICE, files=[("images", ("fake.png", b"not-demo", "image/png"))]),
          403, "private_media_blocked")
    error(client.post(route, headers=ALICE, files={"demo": ("false", b"true")}), 422, "unexpected_media_field")
    runtime.settings.gemini_demo_mode = False
    error(client.post(f"{route}?demo=true", headers=ALICE), 403, "private_media_blocked")
    error(client.get("/api/ai/demo/photo", headers=ALICE), 404, "demo_not_available")
    sdk.assert_not_called()


@pytest.mark.parametrize(
    ("case", "status", "code"),
    [("empty", 422, "empty_media"), ("many", 413, "too_many_files"), ("individual", 413, "media_too_large"),
     ("total", 413, "media_too_large"), ("wrong", 415, "multipart_required")],
)
def test_upload_limits(multimodal, case, status, code):
    client, _, _, runtime, sdk = multimodal
    iid = inspection(client)
    sample = demo_sample("photo").data
    files = [("images", ("x", sample))]
    if case == "empty":
        files = [("images", ("x", b""))]
    elif case == "many":
        files *= 6
    elif case == "individual":
        runtime.settings.gemini_max_image_bytes = len(sample) - 1
    elif case == "total":
        runtime.settings.gemini_max_total_image_bytes = len(sample) * 2 - 1
        files *= 2
    else:
        files = []
    error(post_media(client, iid, files=files), status, code)
    sdk.assert_not_called()


def test_image_formats_exif_corruption_and_dimensions(monkeypatch):
    for codec in ("JPEG", "PNG", "WEBP"):
        with Image.new("RGB", (80, 100)) as image, BytesIO() as buffer:
            exif = Image.Exif()
            exif[0x010E] = "synthetic-private-metadata"
            exif[0x0112] = 6
            image.save(buffer, codec, exif=exif)
            prepared = prepare_image(buffer.getvalue())
            with Image.open(BytesIO(prepared.data)) as decoded:
                assert decoded.size == (100, 80) and not decoded.getexif()
            assert b"synthetic-private-metadata" not in prepared.data
    with Image.new("RGB", (8, 8)) as image, BytesIO() as buffer:
        image.save(buffer, "GIF")
        with pytest.raises(HTTPException, match="unsupported_image"):
            prepare_image(buffer.getvalue())
    with pytest.raises(HTTPException, match="invalid_image"):
        prepare_image(b"synthetic-invalid-jpeg")
    monkeypatch.setattr("app.ai.media.MAX_IMAGE_PIXELS", 1)
    with pytest.raises(HTTPException, match="image_dimensions_exceeded"):
        prepare_image(demo_sample("photo").data)


def test_video_formats_corruption_and_duration():
    video = demo_sample("video").data
    with pytest.raises(HTTPException, match="video_duration_exceeded"):
        prepare_video(video, 1, len(video) * 2)
    with pytest.raises(HTTPException, match="invalid_video"):
        prepare_video(video[:100], 60, len(video) * 2)
    with pytest.raises(HTTPException, match="unsupported_video"):
        prepare_video(demo_sample("photo").data, 60, len(video) * 2)


def test_video_encoder_drops_audio_and_metadata():
    with BytesIO() as source:
        with av.open(source, mode="w", format="mp4") as output:
            output.metadata["comment"] = "synthetic-private-metadata"
            video = output.add_stream("libx264", rate=6)
            video.codec_context.width = 64
            video.codec_context.height = 64
            video.codec_context.pix_fmt = "yuv420p"
            audio = output.add_stream("aac", rate=48000)
            with Image.new("RGB", (64, 64)) as image:
                for index in range(6):
                    frame = av.VideoFrame.from_image(image)
                    frame.pts = index
                    output.mux(video.encode(frame))
            output.mux(video.encode())
            samples = av.AudioFrame(format="fltp", layout="mono", samples=1024)
            samples.sample_rate = 48000
            samples.planes[0].update(bytes(samples.planes[0].buffer_size))
            output.mux(audio.encode(samples))
            output.mux(audio.encode())
        data = source.getvalue()
    assert b"synthetic-private-metadata" in data
    with av.open(BytesIO(data)) as original:
        assert len(original.streams.audio) == 1
    cleaned, duration = prepare_video(data, 60, 100_000)
    assert duration == 1
    assert b"synthetic-private-metadata" not in cleaned.data
    with av.open(BytesIO(cleaned.data)) as result:
        assert len(result.streams.audio) == 0


def test_streaming_cap_applies_without_content_length(multimodal):
    client, _, _, runtime, sdk = multimodal
    iid = inspection(client)
    runtime.settings.gemini_max_image_bytes = 16
    runtime.settings.gemini_max_total_image_bytes = 16
    boundary = b"test-boundary"
    content = iter([
        b'--test-boundary\r\nContent-Disposition: form-data; name="ima',
        b'ges"; filename="x.png"\r\n\r\n',
        b'x' * 17,
        b'\r\n--test-boundary--\r\n',
    ])
    response = client.post(
        f"/api/inspections/{iid}/analyze/images", content=content,
        headers=ALICE | {"Content-Type": f"multipart/form-data; boundary={boundary.decode()}"},
    )
    error(response, 413, "media_too_large")
    sdk.assert_not_called()


def test_provider_retries_only_transient_errors_and_releases_capacity(multimodal):
    client, _, _, runtime, sdk = multimodal
    iid = inspection(client)
    runtime.settings.gemini_max_retries = 1
    sdk.side_effect = [errors.ServerError(503, {}), provider_response(report(ROW))]
    assert post_media(client, iid).status_code == 200
    assert sdk.await_count == 2
    assert not runtime.active
    iid = inspection(client)
    sdk.reset_mock(side_effect=True)
    sdk.side_effect = errors.ClientError(429, {})
    error(post_media(client, iid), 429, "gemini_quota_exhausted")
    sdk.assert_awaited_once()
    assert not runtime.active


def test_revocation_interrupts_waiting_provider_task(multimodal, monkeypatch):
    client, repository, _, runtime, sdk = multimodal
    iid = inspection(client)
    stopped = []
    monkeypatch.setattr("app.modules.inspections.analysis.POLL_SECONDS", 0.01)

    async def waiting_provider(**kwargs):
        repository.documents["users/alice/consents/image_analysis"]["granted"] = False
        try:
            await asyncio.sleep(10)
        finally:
            stopped.append(True)

    sdk.side_effect = waiting_provider
    error(post_media(client, iid), 403, "consent_required")
    assert stopped == [True]
    assert not runtime.active and repository.documents[f"inspections/{iid}"]["status"] == "cancelled"


@pytest.mark.parametrize(
    ("payload", "duration", "code"),
    [
        ("{invalid}", None, "gemini_invalid_response"),
        (report(ROW | {"classification": "confirmed"}), None, "gemini_invalid_response"),
        (report(ROW | {"observation": "Afirmación médica inventada"}), None, "gemini_invalid_response"),
        (report(ROW | {"evidence": "dark"}), None, "gemini_invalid_response"),
        (report(ROW | {"image_index": 1}), None, "gemini_invalid_response"),
        (report(ROW | {"image_index": None, "timestamp_seconds": 2}), 2, "gemini_invalid_response"),
        (report(ROW | {"knowledge_id": "fake"}), None, "gemini_unknown_source"),
        (report(ROW | {"knowledge_id": "remove_unused_objects"}), None, "gemini_unknown_source"),
    ],
)
def test_provider_schema_rejects_invalid_payloads(payload, duration, code):
    with pytest.raises(HTTPException, match=code):
        validate_report(payload, Knowledge(), images=1, duration=duration)


@pytest.mark.parametrize("mutation", ["duplicate", "bad_source", "incomplete"])
def test_knowledge_validates_ids_and_sources(tmp_path, mutation):
    assert Knowledge().entries["wash_cover_storage"].source_id in Knowledge().sources
    sources = json.loads((DATA / "sources.json").read_bytes())
    records = json.loads((DATA / "dengue_prevention.json").read_bytes())
    if mutation == "duplicate":
        records.append(deepcopy(records[0]))
    elif mutation == "bad_source":
        records[0]["source_id"] = "missing"
    else:
        del records[0]["limitations"]
    (tmp_path / "sources.json").write_text(json.dumps(sources), encoding="utf-8")
    (tmp_path / "dengue_prevention.json").write_text(json.dumps(records), encoding="utf-8")
    with pytest.raises(ValueError):
        Knowledge(tmp_path)


@pytest.mark.parametrize(
    ("failure", "status", "code"),
    [
        (errors.ClientError(429, {}), 429, "gemini_quota_exhausted"),
        (errors.ClientError(404, {}), 503, "gemini_model_unavailable"),
        (errors.ClientError(403, {}), 503, "gemini_invalid_credentials"),
        (errors.ClientError(400, {"error": {"details": [{"reason": "API_KEY_INVALID"}]}}), 503, "gemini_invalid_credentials"),
        (httpx2.ConnectError("synthetic-provider-data"), 503, "gemini_network_error"),
        (httpx2.ReadTimeout("synthetic-provider-data"), 504, "gemini_timeout"),
    ],
)
def test_provider_failure_sanitized_and_no_partial_results(multimodal, failure, status, code, caplog):
    client, repository, _, _, sdk = multimodal
    iid = inspection(client)
    sdk.side_effect = failure
    error(post_media(client, iid), status, code)
    assert client.get(f"/api/inspections/{iid}", headers=ALICE).json()["status"] == "failed"
    assert not [path for path in repository.documents if "/detections/" in path]
    assert "synthetic-provider-data" not in caplog.text


def test_provider_safety_and_validation_fail_without_persisting_raw_output(multimodal):
    client, repository, _, _, sdk = multimodal
    iid = inspection(client)
    sdk.return_value = types.GenerateContentResponse(prompt_feedback={"block_reason": "SAFETY"})
    error(post_media(client, iid), 422, "gemini_safety_blocked")
    iid = inspection(client)
    sdk.return_value = provider_response('{"synthetic_private_marker":"never persist"}')
    error(post_media(client, iid), 502, "gemini_invalid_response")
    assert "synthetic_private_marker" not in str(repository.documents)


@pytest.mark.parametrize("change", ["cancel", "revoke", "firestore"])
def test_late_results_cannot_overwrite_cancel_or_revocation_or_partially_commit(multimodal, change, monkeypatch):
    client, repository, _, runtime, sdk = multimodal
    iid = inspection(client)
    service = InspectionAnalysis(repository, "alice", runtime)
    original = repository.atomic

    async def maybe_fail(operation):
        if change == "firestore" and operation.__name__ == "finish":
            raise api_error(503, "firestore_unavailable")
        return await original(operation)

    async def generate(**kwargs):
        if change == "cancel":
            await service.inspections.cancel(iid)
        elif change == "revoke":
            path = "users/alice/consents/image_analysis"
            repository.documents[path]["granted"] = False
        return provider_response(report(ROW))

    monkeypatch.setattr(repository, "atomic", maybe_fail)
    sdk.side_effect = generate
    status, code = {
        "cancel": (409, "invalid_inspection_transition"),
        "revoke": (403, "consent_required"),
        "firestore": (503, "firestore_unavailable"),
    }[change]
    error(post_media(client, iid), status, code)
    assert not [path for path in repository.documents if "/detections/" in path]
    assert repository.documents[f"inspections/{iid}"]["status"] == ("failed" if change == "firestore" else "cancelled")


def test_duplicate_claim_is_fenced_across_workers(multimodal):
    client, repository, _, runtime, _ = multimodal
    iid = inspection(client)
    first, second = (InspectionAnalysis(repository, "alice", runtime) for _ in range(2))

    async def race():
        results = await asyncio.gather(first._claim(iid, "images", "first"), second._claim(iid, "images", "second"),
                                       return_exceptions=True)
        assert sum(result is None for result in results) == 1
        assert next(result for result in results if result is not None).detail == {"code": "analysis_in_progress"}

    client.portal.call(race)


def test_openapi_advertises_multipart_and_bearer(multimodal):
    client, _, _, _, _ = multimodal
    schema = client.get("/openapi.json").json()
    fields = {"images": "array", "video": "string"}
    for field, expected_type in fields.items():
        endpoint = schema["paths"][f"/api/inspections/{{inspection_id}}/analyze/{field}"]["post"]
        assert endpoint["security"] == [{"FirebaseIDToken": []}]
        assert endpoint["requestBody"]["content"]["multipart/form-data"]["schema"]["properties"][field]["type"] == expected_type


def test_real_genai_sdk_serializes_inline_parts_and_schema_without_network():
    from google import genai

    async def exercise():
        runtime = GeminiRuntime(Settings(
            _env_file=None, gemini_enabled=True, gemini_api_key="synthetic-local-key"
        ))
        runtime.knowledge = Knowledge()
        requests = []

        async def respond(request):
            requests.append(request)
            payload = json.loads(await request.aread())
            config = payload["generationConfig"]
            assert config["responseMimeType"] == "application/json"
            assert "findings" in config["responseJsonSchema"]["properties"]
            assert payload["contents"][0]["parts"][1]["inlineData"]["mime_type"] == "image/jpeg"
            assert "grant_id" not in request.content.decode()
            return httpx2.Response(200, json={"candidates": [{
                "finishReason": "STOP", "content": {"role": "model", "parts": [{"text": report(ROW)}]},
            }]})

        transport = httpx2.MockTransport(respond)
        async with httpx2.AsyncClient(transport=transport) as http:
            runtime.client = genai.Client(
                api_key="synthetic-local-key", vertexai=False,
                http_options=types.HttpOptions(httpx_async_client=http),
            )
            try:
                output = await runtime.generate(
                    "images", [prepare_image(demo_sample("photo").data)], None, AsyncMock()
                )
                assert validate_report(output, runtime.knowledge, images=1, duration=None)[0]
                assert len(requests) == 1
            finally:
                await runtime.close()

    asyncio.run(exercise())


def test_live_diagnostic_sends_synthetic_frame_counts_audio_and_closes(monkeypatch, capsys):
    from scripts import check_gemini_live

    sent = []
    closed = []

    class Session:
        async def send_realtime_input(self, **kwargs):
            sent.append(kwargs)

        async def receive(self):
            yield SimpleNamespace(server_content=SimpleNamespace(
                model_turn=SimpleNamespace(parts=[
                    SimpleNamespace(inline_data=types.Blob(data=b"\x00\x00", mime_type="audio/pcm"))
                ]), turn_complete=False,
            ))
            yield SimpleNamespace(server_content=None)
            yield SimpleNamespace(server_content=SimpleNamespace(model_turn=None, turn_complete=True))

    @asynccontextmanager
    async def connect(**kwargs):
        assert kwargs["model"] == "gemini-4-live"
        assert kwargs["config"].http_options.api_version == "v1beta"
        try:
            yield Session()
        finally:
            closed.append(True)

    client = SimpleNamespace(live=SimpleNamespace(connect=connect))
    monkeypatch.setattr(GeminiRuntime, "initialize", lambda self: None)
    monkeypatch.setattr(GeminiRuntime, "require_client", lambda self: client)
    result = asyncio.run(check_gemini_live.check(True))
    assert result == 0
    assert closed and sent[0]["video"].mime_type == "image/jpeg" and "text" in sent[1]
    assert "turno sintético con audio verificado" in capsys.readouterr().out
