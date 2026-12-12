from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
import logging

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.health import router as health_router
from app.api.readiness import router as readiness_router
from app.ai.client import GeminiRuntime
from app.core.config import Settings
from app.core.errors import ErrorResponse
from app.core.firebase import FirebaseInitializationError, FirebaseRuntime
from app.modules.consents.router import router as consents_router
from app.modules.detections.router import router as detections_router
from app.modules.homes.router import router as homes_router
from app.modules.inspections.router import router as inspections_router
from app.modules.inspections.analysis_router import router as analysis_router
from app.modules.location.router import router as location_router
from app.modules.rooms.router import router as rooms_router
from app.modules.users.router import router as users_router

DESCRIPTION = "Backend de prevención del dengue mediante inteligencia artificial multimodal"
logger = logging.getLogger(__name__)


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
        gemini = GeminiRuntime(settings)
        application.state.firebase = firebase
        application.state.gemini = gemini
        try:
            try:
                await firebase.initialize()
            except FirebaseInitializationError:
                if settings.firebase_required:
                    raise
            try:
                gemini.initialize()
            except Exception:
                logger.warning("Gemini: no se pudo preparar el cliente local")
            yield
        finally:
            try:
                await gemini.close()
            except Exception:
                logger.warning("Gemini: no se pudo cerrar el cliente")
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
    for router in (
        users_router, homes_router, rooms_router, location_router, consents_router,
        inspections_router, analysis_router, detections_router,
    ):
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
