"""Análisis de fotos y verificación de correcciones (Bloque 03).

Orden de controles: propiedad, estado, modo y consentimiento → habilitación del proveedor →
validación y saneamiento en memoria → Gemini con salida estructurada, validación y filtro →
persistencia del reporte estructurado en una transacción que repite los controles.
"""

import logging
import time
from uuid import uuid4

from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import api_error
from app.infrastructure.firestore.repository import Repository
from app.infrastructure.gemini.client import GeminiGateway, GeminiUnavailableError
from app.modules.analysis import media
from app.modules.analysis.prompts import analysis_prompt, verification_prompt
from app.modules.analysis.safety import unsafe
from app.modules.analysis.schemas import (
    ANALYSIS_SCHEMA, VERIFICATION_SCHEMA, AnalysisResponse, AnalyzeInput, Finding, ModelAnalysis,
    ModelVerification, VerificationResponse, VerifyInput, rank,
)
from app.modules.common import utc_now
from app.modules.inspections.schemas import InspectionMode
from app.modules.inspections.service import InspectionService

logger = logging.getLogger(__name__)
DEMO_MODEL = "demo"


def report_id() -> str:
    """32 hex ordenables por tiempo para el historial de reportes."""
    return f"{time.time_ns() // 1000:016x}{uuid4().hex[:16]}"


def demo_analysis(context: str) -> ModelAnalysis:
    if context == "flood":
        return ModelAnalysis.model_validate({
            "findings": [
                {"object": "Charco junto a la canaleta", "status": "with_water",
                 "explanation": "Quedó agua estancada en el piso después de la lluvia.", "box": [600, 80, 950, 520]},
                {"object": "Canaleta del techo", "status": "uncertain",
                 "explanation": "No se ve bien si tiene agua; revísala de cerca.", "box": [40, 300, 180, 990]},
            ],
            "summary": "Después de la lluvia quedó agua estancada que puede ser criadero del zancudo. "
                       "Sécala y revisa la canaleta.",
        })
    return ModelAnalysis.model_validate({
        "findings": [
            {"object": "Balde azul", "status": "with_water",
             "explanation": "Se ve agua dentro y no tiene tapa.", "box": [330, 120, 980, 560]},
            {"object": "Florero", "status": "uncovered",
             "explanation": "Está destapado y puede juntar agua.", "box": [200, 640, 520, 820]},
        ],
        "summary": "En este ambiente hay un recipiente con agua que puede ser criadero del zancudo. "
                   "Vacíalo, escobíllalo y tápalo.",
    })


def demo_verification() -> ModelVerification:
    return ModelVerification.model_validate({
        "result": "corrected", "findings": [],
        "summary": "En la foto de después ya no se ve agua en el recipiente. ¡Buen trabajo!",
    })


def reconcile(result: str, findings: list[Finding]) -> str:
    """Evidencia insuficiente o riesgo visible nunca confirma una corrección."""
    if result == "corrected" and findings:
        return "needs_review"
    return result


class AnalysisService:
    def __init__(
        self, repository: Repository, uid: str, settings: Settings, gemini: GeminiGateway | None
    ) -> None:
        self.inspections = InspectionService(repository, uid, settings.privacy_notice_version)
        self.settings = settings
        self.gemini = gemini

    def _gate(self) -> None:
        if self.settings.gemini_demo_mode:
            return
        if not self.settings.gemini_private_media_allowed or self.gemini is None:
            raise api_error(503, "media_processing_disabled")

    def _image(self, image_base64: str, mime_type: str) -> bytes:
        return media.sanitize(media.decode(image_base64, self.settings.gemini_max_image_bytes), mime_type)

    async def _call(self, prompt: str, images: list[bytes], schema: dict, output: type[ModelAnalysis]) -> ModelAnalysis:
        assert self.gemini is not None
        for _ in range(self.settings.gemini_max_retries + 1):
            try:
                raw = await self.gemini.generate_json(self.settings.gemini_model_image, prompt, images, schema)
                parsed = output.model_validate_json(raw)
            except (GeminiUnavailableError, ValidationError, ValueError):
                logger.info("Análisis: salida no válida o proveedor no disponible; reintento")
                continue
            texts = [parsed.summary, *(f"{item.object} {item.explanation}" for item in parsed.findings)]
            if unsafe(texts):
                logger.info("Análisis: salida rechazada por el filtro de seguridad; reintento")
                continue
            return parsed
        raise api_error(502, "analysis_failed")

    async def analyze(self, inspection_id: str, body: AnalyzeInput) -> AnalysisResponse:
        await self.inspections.authorize_media(inspection_id, InspectionMode.IMAGES)
        self._gate()
        image = self._image(body.image_base64, body.mime_type)
        try:
            if self.settings.gemini_demo_mode:
                parsed, model, ai = demo_analysis(body.context), DEMO_MODEL, False
            else:
                parsed = await self._call(analysis_prompt(body.context), [image], ANALYSIS_SCHEMA, ModelAnalysis)
                model, ai = self.settings.gemini_model_image, True
        finally:
            del image
        findings = rank(parsed.findings)
        await self._save(inspection_id, "analysis", findings, parsed.summary, model, context=body.context)
        return AnalysisResponse(findings=findings, summary=parsed.summary, model=model, ai_generated=ai)

    async def verify(self, inspection_id: str, body: VerifyInput) -> VerificationResponse:
        inspection = await self.inspections.authorize_media(inspection_id, InspectionMode.IMAGES)
        self._gate()
        limit = self.settings.gemini_max_total_image_bytes
        if len(body.before_image_base64) + len(body.after_image_base64) > (limit * 4) // 3 + 8:
            raise api_error(413, "image_too_large")
        images = [self._image(body.before_image_base64, body.mime_type),
                  self._image(body.after_image_base64, body.mime_type)]
        try:
            if self.settings.gemini_demo_mode:
                parsed, model, ai = demo_verification(), DEMO_MODEL, False
            else:
                previous = (inspection.get("latest_report") or {}).get("findings", [])
                parsed = await self._call(verification_prompt(previous), images, VERIFICATION_SCHEMA, ModelVerification)
                model, ai = self.settings.gemini_model_image, True
        finally:
            images.clear()
        findings = rank(parsed.findings)
        result = reconcile(parsed.result, findings)
        await self._save(inspection_id, "verification", findings, parsed.summary, model, result=result)
        return VerificationResponse(
            result=result, findings=findings, summary=parsed.summary, model=model, ai_generated=ai
        )

    async def _save(
        self, inspection_id: str, kind: str, findings: list[Finding], summary: str, model: str,
        *, context: str | None = None, result: str | None = None,
    ) -> None:
        report = {
            "id": report_id(), "kind": kind, "context": context, "result": result,
            "findings": [finding.model_dump() for finding in findings],
            "summary": summary, "model": model, "created_at": utc_now(),
        }
        await self.inspections.save_report(inspection_id, InspectionMode.IMAGES, report)
