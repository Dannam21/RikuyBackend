import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import timedelta
from time import monotonic

from fastapi import HTTPException

from app.ai.client import GeminiRuntime, ModelMode
from app.ai.media import MediaPart
from app.ai.prompts import PROMPT_VERSION
from app.ai.response_validator import (
    EVIDENCE_TEXT, OBJECT_NAMES, PRIORITIES, ValidatedFinding, validate_report,
)
from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Repository, Transaction
from app.modules.common import resource_id, utc_now
from app.modules.detections.schemas import Detection, InspectionSummary
from app.modules.detections.service import detections_path, summarize
from app.modules.inspections.schemas import InspectionStatus
from app.modules.inspections.service import InspectionService, inspection_path

logger = logging.getLogger(__name__)
POLL_SECONDS = 3


class InspectionAnalysis:
    def __init__(self, repository: Repository, uid: str, runtime: GeminiRuntime) -> None:
        self.repository = repository
        self.runtime = runtime
        self.inspections = InspectionService(repository, uid, runtime.settings.privacy_notice_version)

    async def check(self, inspection_id: str, mode: ModelMode) -> None:
        async def read(transaction: Transaction) -> None:
            await self._eligible(transaction, inspection_id, mode)

        await self.repository.atomic(read)

    async def analyze(
        self, inspection_id: str, mode: ModelMode, media: list[MediaPart],
        duration: float | None, disconnected: Callable[[], Awaitable[bool]],
    ) -> InspectionSummary:
        started = monotonic()
        attempt = resource_id()
        await self._claim(inspection_id, mode, attempt)
        guard_lock = asyncio.Lock()

        async def guard() -> None:
            async def verify(transaction: Transaction) -> None:
                await self._active(transaction, inspection_id, attempt)

            async with guard_lock:
                if await disconnected():
                    raise api_error(409, "analysis_disconnected")
                await self.repository.atomic(verify)

        task = asyncio.create_task(self.runtime.generate(mode, media, duration, guard))
        try:
            while not (await asyncio.wait({task}, timeout=POLL_SECONDS))[0]:
                await guard()
            raw = await task
            knowledge = self.runtime.knowledge
            if knowledge is None:
                raise api_error(503, "gemini_unavailable")
            findings, limitations = validate_report(raw, knowledge, images=len(media), duration=duration)
            if await disconnected():
                raise api_error(409, "analysis_disconnected")
            summary = await self._finish(inspection_id, attempt, mode, findings, limitations)
            logger.info("Analysis: mode=%s outcome=completed elapsed_ms=%d", mode, (monotonic() - started) * 1000)
            return summary
        except HTTPException as error:
            task.cancel()
            code = error.detail.get("code") if isinstance(error.detail, dict) else None
            cancelled = code in {
                "analysis_disconnected", "consent_required", "consent_changed", "home_not_found", "room_not_found",
            }
            await self._abort(inspection_id, attempt, cancelled=cancelled)
            logger.info(
                "Analysis: mode=%s outcome=%s elapsed_ms=%d",
                mode, "cancelled" if cancelled else "rejected", (monotonic() - started) * 1000,
            )
            raise
        except asyncio.CancelledError:
            task.cancel()
            await self._abort(inspection_id, attempt, cancelled=True)
            raise
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _eligible(self, transaction: Transaction, inspection_id: str, mode: ModelMode) -> Document:
        inspection = await self.inspections.get(inspection_id, reader=transaction)
        if inspection["mode"] != mode:
            raise api_error(409, "inspection_mode_mismatch")
        status = inspection["status"]
        if status not in {InspectionStatus.CREATED, InspectionStatus.IN_PROGRESS}:
            code = {
                InspectionStatus.CANCELLED: "inspection_cancelled",
                InspectionStatus.COMPLETED: "inspection_already_processed",
            }.get(status, "invalid_inspection_transition")
            raise api_error(409, code)
        if inspection.get("analysis_attempt") and inspection["analysis_expires_at"] > utc_now():
            raise api_error(409, "analysis_in_progress")
        await self.inspections.check_processing_scope(transaction, inspection)
        return inspection

    async def _claim(self, inspection_id: str, mode: ModelMode, attempt: str) -> None:
        async def claim(transaction: Transaction) -> None:
            inspection = await self._eligible(transaction, inspection_id, mode)
            now = utc_now()
            inspection.update(
                status=InspectionStatus.IN_PROGRESS.value,
                started_at=inspection["started_at"] or now, updated_at=now, analysis_attempt=attempt,
                analysis_expires_at=now + timedelta(seconds=self.runtime.settings.gemini_timeout_seconds + 30),
            )
            transaction.set(inspection_path(inspection_id), inspection)

        await self.repository.atomic(claim)

    async def _active(self, transaction: Transaction, inspection_id: str, attempt: str) -> Document:
        inspection = await self.inspections.require_processing(transaction, inspection_id)
        if inspection.get("analysis_attempt") != attempt or inspection["analysis_expires_at"] <= utc_now():
            raise api_error(409, "analysis_attempt_expired")
        return inspection

    async def _finish(
        self, inspection_id: str, attempt: str, mode: ModelMode,
        findings: list[ValidatedFinding], limitations: list[str],
    ) -> InspectionSummary:
        ids = [resource_id() for _ in findings]

        async def finish(transaction: Transaction) -> InspectionSummary:
            inspection = await self._active(transaction, inspection_id, attempt)
            now = utc_now()
            detections = [
                self._detection(identifier, inspection, finding, self.runtime.model(mode), now)
                for identifier, finding in zip(ids, findings, strict=True)
            ]
            for detection in detections:
                document = detection.model_dump()
                document["recommendation"] = detection.recommendation.model_dump(mode="json")
                transaction.set(f"{detections_path(inspection_id)}/{detection.id}", document)
            inspection.update(
                status=InspectionStatus.COMPLETED.value, findings_count=len(detections),
                completed_at=now, updated_at=now, analysis_limitations=limitations,
            )
            inspection.pop("analysis_attempt")
            inspection.pop("analysis_expires_at")
            transaction.set(inspection_path(inspection_id), inspection)
            return summarize(inspection, sorted(detections, key=lambda item: item.id))

        return await self.repository.atomic(finish)

    @staticmethod
    def _detection(identifier, inspection, finding, model, now) -> Detection:
        row, recommend = finding.record, finding.recommendation
        evidence = EVIDENCE_TEXT[row.evidence]
        return Detection(
            id=identifier, inspection_id=inspection["id"], home_id=inspection["home_id"],
            room_id=inspection["room_id"], classification=row.classification, category=row.category,
            object_name=OBJECT_NAMES[row.category], observation=evidence, visible_evidence=evidence,
            priority=PRIORITIES[row.classification], recommendation=recommend,
            uncertainty_reason=evidence if row.classification in {"needs_review", "insufficient_evidence"} else None,
            knowledge_source_ids=[recommend.source_id] if recommend.source_id else [],
            image_index=row.image_index, timestamp_seconds=row.timestamp_seconds,
            timestamp_is_approximate=row.timestamp_seconds is not None, region=row.region,
            created_at=now, model_version=model, prompt_version=PROMPT_VERSION,
        )

    async def _abort(self, inspection_id: str, attempt: str, *, cancelled: bool) -> None:
        async def abort(transaction: Transaction) -> None:
            inspection = await self.inspections.get(inspection_id, reader=transaction)
            if inspection.get("analysis_attempt") != attempt or inspection["status"] != InspectionStatus.IN_PROGRESS:
                return
            inspection.pop("analysis_attempt")
            inspection.pop("analysis_expires_at")
            target = InspectionStatus.CANCELLED if cancelled else InspectionStatus.FAILED
            inspection.update(status=target.value, updated_at=utc_now())
            transaction.set(inspection_path(inspection_id), inspection)

        try:
            await self.repository.atomic(abort)
        except HTTPException:
            logger.warning("Inspection: analysis state recovery deferred until lease expiration")
