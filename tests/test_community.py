from collections.abc import Iterator
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from firebase_admin import auth

from app.api.dependencies import get_repository
from app.core.config import Settings
from app.core.firebase import FirebaseRuntime
from app.main import create_app
from app.modules.community.moderation import Verdict, parse_verdict
from tests.test_block02 import ALICE, BOB, MemoryRepository

UBIGEO = "010101"
OTHER_UBIGEO = "010103"


class FakeModerator:
    def __init__(self, useful: bool | None = True) -> None:
        self.useful = useful
        self.calls = 0

    async def review(self, text: str) -> Verdict | None:
        self.calls += 1
        return None if self.useful is None else Verdict(self.useful, "motivo sintético")


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, MemoryRepository, FakeModerator]]:
    application = create_app(Settings(_env_file=None, firebase_enabled=False))
    repository = MemoryRepository()
    moderator = FakeModerator()
    application.state.community_moderator = moderator
    firebase_app = object()
    monkeypatch.setattr(FirebaseRuntime, "get_auth_app", lambda self: firebase_app)
    monkeypatch.setattr(auth, "verify_id_token", Mock(side_effect=lambda t, **_: {"uid": t.split(".")[1]}))
    application.dependency_overrides[get_repository] = lambda: repository
    with TestClient(application) as client:
        for headers, name in ((ALICE, "Alicia"), (BOB, "Beto")):
            assert client.post("/api/users/me/profile", headers=headers, json={"display_name": name}).status_code == 200
        yield client, repository, moderator


def post(client, text="Tapa los baldes y escobíllalos cada semana", headers=ALICE, kind="post", **extra):
    return client.post("/api/community/posts", headers=headers, json={"kind": kind, "text": text, **extra})


def test_create_and_list_newest_first_without_private_data(api) -> None:
    client, repository, _ = api
    first = post(client, "Volteé los baldes del patio", ubigeo=UBIGEO)
    second = post(client, "Limpié la canaleta del techo", ubigeo=UBIGEO)
    assert first.status_code == 201 and second.status_code == 201
    body = second.json()
    assert body["status"] == "published" and body["author_alias"] == "Alicia" and body["mine"] is True
    assert "author_uid" not in body and "ubigeo" not in body
    listed = client.get(f"/api/community/posts?kind=post&ubigeo={UBIGEO}", headers=BOB).json()
    assert [p["id"] for p in listed["items"]] == [second.json()["id"], first.json()["id"]]
    assert all(p["mine"] is False for p in listed["items"])
    assert "alice" not in str(listed)


def test_like_toggles_once_per_user(api) -> None:
    client, _, _ = api
    post_id = post(client).json()["id"]
    assert client.post(f"/api/community/posts/{post_id}/like", headers=BOB).json() == {"likes": 1, "liked": True}
    assert client.post(f"/api/community/posts/{post_id}/like", headers=ALICE).json() == {"likes": 2, "liked": True}
    assert client.post(f"/api/community/posts/{post_id}/like", headers=BOB).json() == {"likes": 1, "liked": False}
    items = client.get("/api/community/posts", headers=ALICE).json()["items"]
    assert items[0]["likes"] == 1 and items[0]["liked_by_me"] is True


def test_only_author_deletes(api) -> None:
    client, repository, _ = api
    post_id = post(client).json()["id"]
    response = client.delete(f"/api/community/posts/{post_id}", headers=BOB)
    assert response.status_code == 403 and response.json() == {"detail": {"code": "not_author"}}
    assert client.delete(f"/api/community/posts/{post_id}", headers=ALICE).status_code == 204
    assert f"community_posts/{post_id}" not in repository.documents


@pytest.mark.parametrize("text", [
    "Toma paracetamol cada 8 horas", "Dale 500 mg al niño", "Mira https://ejemplo.invalid",
    "Escríbeme a vecino@ejemplo.invalid", "Llámame al 987 654 321",
])
def test_moderation_rejects_medicines_links_and_contacts(api, text) -> None:
    client, repository, moderator = api
    response = post(client, text)
    assert response.status_code == 422 and response.json() == {"detail": {"code": "content_not_allowed"}}
    assert moderator.calls == 0
    assert not [k for k in repository.documents if k.startswith("community_posts/")]


def test_health_topics_get_note_and_wait_for_authorities(api) -> None:
    client, _, _ = api
    body = post(client, "La citronela es un repelente natural para el patio").json()
    assert body["flags"] == ["health_note"] and body["status"] == "pending"
    assert client.get("/api/community/posts", headers=BOB).json()["items"] == []
    mine = client.get("/api/community/posts", headers=ALICE).json()["items"]
    assert mine[0]["status"] == "pending" and mine[0]["flags"] == ["health_note"]


def test_gemma_not_useful_or_unavailable_goes_to_review(api) -> None:
    client, _, moderator = api
    moderator.useful = False
    assert post(client, "Vendo zapatillas baratas en el mercado").json()["status"] == "pending"
    moderator.useful = None
    assert post(client, "Revisé el tanque de la azotea").json()["status"] == "pending"


def test_authority_queue_and_review_by_district(api) -> None:
    client, repository, moderator = api
    moderator.useful = False
    pending = post(client, "Mi barrio necesita recojo de basura", ubigeo=UBIGEO).json()
    assert client.get("/api/community/moderation", headers=BOB).status_code == 403
    repository.documents["users/bob"].update(role="municipal", municipal_ubigeo=OTHER_UBIGEO)
    queue = client.get("/api/community/moderation", headers=BOB).json()["items"]
    assert queue == []
    denied = client.post(f"/api/community/moderation/post/{pending['id']}", headers=BOB, json={"decision": "approve"})
    assert denied.status_code == 403 and denied.json() == {"detail": {"code": "forbidden_district"}}
    repository.documents["users/bob"]["municipal_ubigeo"] = UBIGEO
    queue = client.get("/api/community/moderation", headers=BOB).json()["items"]
    assert [i["id"] for i in queue] == [pending["id"]] and queue[0]["ai_reason"] == "motivo sintético"
    ok = client.post(f"/api/community/moderation/post/{pending['id']}", headers=BOB, json={"decision": "approve"})
    assert ok.status_code == 204
    assert client.get(f"/api/community/posts?ubigeo={UBIGEO}", headers=BOB).json()["items"][0]["status"] == "published"


def test_comments_are_moderated_and_counted(api) -> None:
    client, _, moderator = api
    post_id = post(client).json()["id"]
    good = client.post(f"/api/community/posts/{post_id}/comments", headers=BOB, json={"text": "¡Buen consejo, lo haré!"})
    assert good.status_code == 201 and good.json()["status"] == "published"
    moderator.useful = False
    held = client.post(f"/api/community/posts/{post_id}/comments", headers=BOB, json={"text": "Sígueme en mi canal"})
    assert held.json()["status"] == "pending"
    assert len(client.get(f"/api/community/posts/{post_id}/comments", headers=ALICE).json()) == 1
    assert len(client.get(f"/api/community/posts/{post_id}/comments", headers=BOB).json()) == 2
    assert client.get("/api/community/posts", headers=ALICE).json()["items"][0]["comments"] == 1


def test_notice_requires_municipal_role_for_its_district(api) -> None:
    client, repository, _ = api
    notice = {"ubigeo": UBIGEO, "type": "cleanup", "date": "2099-01-10", "sector": "Sector 2", "text": "Saquen sus inservibles"}
    response = client.post("/api/community/notices", headers=ALICE, json=notice)
    assert response.status_code == 403 and response.json() == {"detail": {"code": "forbidden_role"}}
    repository.documents["users/alice"].update(role="municipal", municipal_ubigeo=UBIGEO)
    assert client.post("/api/community/notices", headers=ALICE, json=notice).status_code == 201
    other = client.post("/api/community/notices", headers=ALICE, json={**notice, "ubigeo": OTHER_UBIGEO})
    assert other.status_code == 403
    listed = client.get(f"/api/community/notices?ubigeo={UBIGEO}", headers=BOB).json()
    assert len(listed) == 1 and "author_uid" not in listed[0]


def test_stats_suppress_small_district_cells(api) -> None:
    client, _, _ = api
    client.post("/api/community/join", headers=ALICE, json={"ubigeo": UBIGEO})
    client.post("/api/community/impact", headers=ALICE, json={"ubigeo": UBIGEO, "criaderos_delta": 3, "clean_rooms": 1})
    district = client.get(f"/api/community/stats?ubigeo={UBIGEO}", headers=ALICE).json()
    assert district["members"] is None and district["criaderos_eliminados"] is None
    glob = client.get("/api/community/stats", headers=ALICE).json()
    assert glob["members"] == 1 and glob["criaderos_eliminados"] == 3 and glob["homes_with_clean_room"] == 1
    client.post("/api/community/impact", headers=ALICE, json={"ubigeo": UBIGEO, "criaderos_delta": 4, "clean_rooms": 1})
    district = client.get(f"/api/community/stats?ubigeo={UBIGEO}", headers=ALICE).json()
    assert district["criaderos_eliminados"] == 7 and district["homes_with_clean_room"] is None


def test_daily_post_limit(api) -> None:
    client, _, _ = api
    for i in range(10):
        assert post(client, f"Consejo número {i} sobre baldes").status_code == 201
    response = post(client, "Uno más sobre baldes")
    assert response.status_code == 429 and response.json() == {"detail": {"code": "rate_limited"}}


def test_parse_verdict_ignores_bad_output() -> None:
    assert parse_verdict('{"useful": true, "reason": "Sirve"}') == Verdict(True, "Sirve")
    assert parse_verdict("no es json") is None
    assert parse_verdict('{"useful": "si"}') is None
