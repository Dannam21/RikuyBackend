from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool

from app.ai.client import ModelMode
from app.ai.demo import DemoSample, demo_sample, require_demo_media
from app.ai.media import MAX_INLINE_BYTES, prepare_image, prepare_video, receive_media
from app.api.dependencies import Database
from app.core.errors import ErrorResponse, api_error
from app.core.security import CurrentIdentity
from app.modules.common import ResourceId
from app.modules.detections.schemas import InspectionSummary
from app.modules.inspections.analysis import InspectionAnalysis

router = APIRouter(tags=["Análisis multimodal"])


def multipart_documentation(field: str, *, multiple: bool) -> dict:
    file_schema = {"type": "string", "format": "binary"}
    media = {"type": "array", "items": file_schema, "minItems": 1, "maxItems": 5} if multiple else file_schema
    return {"requestBody": {"required": True, "content": {"multipart/form-data": {
        "schema": {"type": "object", "required": [field], "properties": {field: media}},
    }}}}


async def _analyze(
    inspection_id: str, mode: ModelMode, request: Request, identity: CurrentIdentity, repository: Database,
) -> InspectionSummary:
    runtime = request.app.state.gemini
    settings = runtime.settings
    analysis = InspectionAnalysis(repository, identity.uid, runtime)
    await analysis.check(inspection_id, mode)
    async with runtime.admit(identity.uid):
        if mode == "images":
            files = await receive_media(
                request, b"images", max_files=settings.gemini_max_images_per_request,
                max_file=settings.gemini_max_image_bytes, max_total=settings.gemini_max_total_image_bytes,
            )
            await run_in_threadpool(require_demo_media, files, video=False)
            media = await run_in_threadpool(lambda: [prepare_image(file) for file in files])
            duration = None
            if sum(len(part.data) for part in media) > min(MAX_INLINE_BYTES, settings.gemini_max_total_image_bytes):
                raise api_error(413, "media_too_large")
        else:
            files = await receive_media(
                request, b"video", max_files=1, max_file=settings.gemini_max_video_bytes,
                max_total=settings.gemini_max_video_bytes,
            )
            await run_in_threadpool(require_demo_media, files, video=True)
            part, duration = await run_in_threadpool(
                prepare_video, files[0], settings.gemini_max_video_seconds, settings.gemini_max_video_bytes,
            )
            media = [part]
        files.clear()
        return await analysis.analyze(inspection_id, mode, media, duration, request.is_disconnected)


ERRORS = {
    408: {"model": ErrorResponse, "description": "Tiempo de recepción agotado"},
    413: {"model": ErrorResponse, "description": "Límites de multimedia excedidos"},
    415: {"model": ErrorResponse, "description": "Formato no admitido"},
    429: {"model": ErrorResponse, "description": "Capacidad o cuota agotada"},
    502: {"model": ErrorResponse, "description": "El proveedor no devolvió un resultado válido"},
    504: {"model": ErrorResponse, "description": "Tiempo del proveedor agotado"},
}


@router.post("/inspections/{inspection_id}/analyze/images", responses=ERRORS,
             openapi_extra=multipart_documentation("images", multiple=True))
async def analyze_images(
    inspection_id: ResourceId, request: Request, identity: CurrentIdentity, repository: Database,
) -> InspectionSummary:
    return await _analyze(inspection_id, "images", request, identity, repository)


@router.post("/inspections/{inspection_id}/analyze/video", responses=ERRORS,
             openapi_extra=multipart_documentation("video", multiple=False))
async def analyze_video(
    inspection_id: ResourceId, request: Request, identity: CurrentIdentity, repository: Database,
) -> InspectionSummary:
    return await _analyze(inspection_id, "video", request, identity, repository)


@router.get("/ai/demo/{sample}", response_class=Response)
async def get_demo_sample(sample: DemoSample, request: Request, identity: CurrentIdentity) -> Response:
    runtime = request.app.state.gemini
    if not runtime.settings.gemini_demo_mode:
        raise api_error(404, "demo_not_available")
    part = await run_in_threadpool(demo_sample, sample)
    return Response(part.data, media_type=part.mime_type)
