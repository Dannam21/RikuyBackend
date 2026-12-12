import asyncio
from unittest.mock import AsyncMock

from google.cloud.firestore_v1 import AsyncClient, AsyncQuery

from app.core.config import Settings
from app.core.firebase import FirebaseRuntime
from app.infrastructure.firestore.repository import FirestoreRepository


def test_repository_builds_a_bounded_query_with_real_sdk(monkeypatch):
    runtime = FirebaseRuntime(Settings(
        _env_file=None, app_env="test", firebase_enabled=True, firebase_project_id="demo-rikuy",
        firestore_emulator_host="127.0.0.1:8080",
    ))
    cursor = "a" * 32
    queries = []

    async def read(query, *, transaction, retry, timeout):
        assert transaction is None and retry is None and timeout == 1
        queries.append(query._to_protobuf())
        return []

    monkeypatch.setattr(AsyncQuery, "get", read)

    async def exercise():
        await runtime.initialize()
        try:
            client = runtime.get_firestore_client()
            assert isinstance(client, AsyncClient)
            assert await FirestoreRepository(client, 1).list(
                "homes", {"owner_uid": "synthetic-user", "status": "active"}, 3, cursor
            ) == []
        finally:
            await runtime.close()

    asyncio.run(exercise())
    query = queries[0]
    assert query.limit == 3
    assert query.order_by[0].field.field_path == "__name__"
    assert query.start_at.values[0].reference_value.endswith(f"/documents/homes/{cursor}")
    assert [entry.field_filter.field.field_path for entry in query.where.composite_filter.filters] == [
        "owner_uid", "status",
    ]


def test_production_repository_uses_sdk_transaction(monkeypatch):
    from google.cloud.firestore_v1 import AsyncTransaction

    runtime = FirebaseRuntime(Settings(
        _env_file=None, app_env="test", firebase_enabled=True, firebase_project_id="demo-rikuy",
        firestore_emulator_host="127.0.0.1:8080",
    ))
    begin = AsyncMock()
    commit = AsyncMock()
    monkeypatch.setattr(AsyncTransaction, "_begin", begin)
    monkeypatch.setattr(AsyncTransaction, "_commit", commit)

    async def exercise():
        await runtime.initialize()
        try:
            repository = FirestoreRepository(runtime.get_firestore_client(), 1)

            async def write(transaction):
                transaction.set("users/synthetic-user", {"uid": "synthetic-user"})
                return "saved"

            assert await repository.atomic(write) == "saved"
        finally:
            await runtime.close()

    asyncio.run(exercise())
    begin.assert_awaited_once()
    commit.assert_awaited_once()
