from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.api.health import router as health_router
from app.api.readiness import router as readiness_router
from app.core.config import Settings
from app.core.firebase import FirebaseInitializationError, FirebaseRuntime

DESCRIPTION = "Backend de prevención del dengue mediante inteligencia artificial multimodal"


class ServiceInfo(BaseModel):
    name: str
    version: str
    description: str
    docs: str


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        firebase = FirebaseRuntime(settings)
        application.state.firebase = firebase
        try:
            try:
                await firebase.initialize()
            except FirebaseInitializationError:
                if settings.firebase_required:
                    raise
            yield
        finally:
            await firebase.close()

    app = FastAPI(
        lifespan=lifespan,
        title=settings.app_name,
        version=settings.app_version,
        description=DESCRIPTION,
        debug=settings.debug,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_headers=["Authorization"],
    )
    app.include_router(health_router)
    app.include_router(readiness_router)

    @app.get("/", tags=["Sistema"], summary="Consultar información del servicio")
    async def root() -> ServiceInfo:
        return ServiceInfo(
            name=settings.app_name,
            version=settings.app_version,
            description=DESCRIPTION,
            docs="/docs",
        )

    return app
