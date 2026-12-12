import asyncio
import os
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.core.firebase import FirebaseRuntime

pytestmark = pytest.mark.integration


def test_emulator_round_trip() -> None:
    host = os.getenv("RIKUY_TEST_FIRESTORE_EMULATOR_HOST")
    if not host:
        pytest.skip("Define RIKUY_TEST_FIRESTORE_EMULATOR_HOST para usar el emulador local")
    settings = Settings(
        _env_file=None,
        app_env="test",
        firebase_enabled=True,
        firebase_required=True,
        firebase_project_id="demo-rikuy",
        firestore_emulator_host=host,
        firebase_credentials_path=None,
        firebase_database_id="(default)",
        firestore_timeout_seconds=5.0,
    )

    async def exercise() -> None:
        runtime = FirebaseRuntime(settings)
        await runtime.initialize()
        try:
            assert await runtime.readiness() == "available"
            client = runtime.get_firestore_client()
            document = client.collection("_integration_tests").document(uuid4().hex)
            rpc = {"retry": None, "timeout": settings.firestore_timeout_seconds}
            try:
                await document.create({"stage": "created"}, **rpc)
                assert (await document.get(**rpc)).to_dict() == {"stage": "created"}
                await document.update({"stage": "updated"}, **rpc)
                assert (await document.get(**rpc)).to_dict() == {"stage": "updated"}
            finally:
                await document.delete(**rpc)
                assert not (await document.get(**rpc)).exists
        finally:
            await runtime.close()

    asyncio.run(exercise())
