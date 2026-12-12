from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.health import router as health_router
from app.api.readiness import router as readiness_router
from app.core.config import Settings
from app.core.errors import ErrorResponse
from app.core.firebase import FirebaseInitializationError, FirebaseRuntime
from app.infrastructure.gemini.client import GeminiClient
from app.modules.analysis.router import router as analysis_router
from app.modules.community.moderation import GemmaModerator
from app.modules.community.router import router as community_router
from app.modules.consents.router import router as consents_router
from app.modules.live.router import router as live_router
from app.modules.guidance.model import GemmaModel
from app.modules.guidance.router import router as guidance_router
from app.modules.homes.router import router as homes_router
from app.modules.inspections.router import router as inspections_router
from app.modules.location.router import router as location_router
from app.modules.rooms.router import router as rooms_router
from app.modules.users.router import router as users_router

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
    app.state.settings = settings
    app.state.guidance_model = GemmaModel(settings) if settings.guidance_model_enabled else None
    app.state.gemini = GeminiClient(settings) if settings.gemini_enabled else None
    app.state.community_moderator = GemmaModerator(settings) if settings.community_moderation_enabled else None

    media_body_limit = (settings.gemini_max_total_image_bytes * 4) // 3 + 65_536
    default_body_limit = 1_048_576

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        # Rechaza por Content-Length antes de leer el cuerpo. Las fotos solo se admiten en analyze/verify.
        length = request.headers.get("content-length")
        if length and request.url.path.startswith("/api/"):
            media_route = request.url.path.endswith(("/analyze", "/verify"))
            limit = media_body_limit if media_route else default_body_limit
            if not length.isdigit() or int(length) > limit:
                code = "image_too_large" if media_route else "payload_too_large"
                return JSONResponse({"detail": {"code": code}}, status_code=413, headers={"Cache-Control": "no-store"})
        return await call_next(request)

    @app.middleware("http")
    async def private_cache_control(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> Response:
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": {"code": "invalid_request"}}, status_code=422)
        return await request_validation_exception_handler(request, error)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, error: StarletteHTTPException) -> Response:
        if request.url.path.startswith("/api/") and not isinstance(error.detail, dict):
            code = {400: "invalid_request", 404: "route_not_found", 405: "method_not_allowed"}.get(
                error.status_code, "request_failed"
            )
            return JSONResponse({"detail": {"code": code}}, status_code=error.status_code, headers=error.headers)
        return await http_exception_handler(request, error)

    @app.exception_handler(ResponseValidationError)
    @app.exception_handler(ValidationError)
    async def invalid_response(request: Request, error: Exception) -> Response:
        return JSONResponse({"detail": {"code": "invalid_response"}}, status_code=500)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(health_router)
    app.include_router(readiness_router)
    api = APIRouter(
        prefix="/api",
        responses={
            401: {"model": ErrorResponse, "description": "ID token ausente o inválido"},
            403: {"model": ErrorResponse, "description": "Cuenta deshabilitada o consentimiento insuficiente"},
            404: {"model": ErrorResponse, "description": "Recurso no disponible para esta identidad"},
            409: {"model": ErrorResponse, "description": "Conflicto con el estado actual"},
            422: {"model": ErrorResponse, "description": "Entrada inválida"},
            503: {"model": ErrorResponse, "description": "Firebase no disponible"},
        },
    )
    for router in (users_router, homes_router, rooms_router, location_router, consents_router, inspections_router,
                   analysis_router, live_router, guidance_router, community_router):
        api.include_router(router)
    app.include_router(api)

    @app.get("/", tags=["Sistema"], summary="Consultar información del servicio")
    async def root() -> ServiceInfo:
        return ServiceInfo(
            name=settings.app_name,
            version=settings.app_version,
            description=DESCRIPTION,
            docs="/docs",
        )

    return app
