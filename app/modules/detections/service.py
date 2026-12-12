from collections import Counter

from app.ai.schemas import MAX_FINDINGS
from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Repository, Transaction
from app.modules.common import Page, page
from app.modules.detections.schemas import Detection, InspectionSummary
from app.modules.inspections.schemas import InspectionStatus
from app.modules.inspections.service import InspectionService, inspection_path


def detections_path(inspection_id: str) -> str:
    return f"{inspection_path(inspection_id)}/detections"


def summarize(inspection: Document, detections: list[Detection]) -> InspectionSummary:
    counts = Counter(detection.classification for detection in detections)
    recommendations = {}
    for detection in detections:
        item = detection.recommendation
        recommendations.setdefault((item.kind, item.knowledge_id, item.text), item)
    return InspectionSummary(
        inspection_id=inspection["id"], home_id=inspection["home_id"], room_id=inspection["room_id"],
        mode=inspection["mode"], status=inspection["status"], created_at=inspection["created_at"],
        completed_at=inspection["completed_at"], total_findings=len(detections),
        potential_breeding_sites_count=counts["potential_breeding_site"],
        needs_review_count=counts["needs_review"], no_visible_risk_count=counts["no_visible_risk"],
        insufficient_evidence_count=counts["insufficient_evidence"],
        priority_observations=sorted(
            (item for item in detections if item.priority in {"high", "medium"}),
            key=lambda item: (item.priority != "high", item.id),
        )[:5],
        recommendations=list(recommendations.values()), limitations=inspection.get("analysis_limitations", []),
    )


class DetectionService:
    def __init__(self, repository: Repository, uid: str, notice_version: str) -> None:
        self.repository = repository
        self.inspections = InspectionService(repository, uid, notice_version)

    async def list(self, inspection_id: str, limit: int, cursor: str | None) -> Page[Detection]:
        inspection = await self.inspections.get(inspection_id)
        if inspection["status"] != InspectionStatus.COMPLETED:
            return page(Detection, [], limit)
        rows = await self.repository.list(detections_path(inspection_id), {}, limit + 1, cursor)
        return page(Detection, rows, limit)

    async def get(self, inspection_id: str, detection_id: str) -> Detection:
        inspection = await self.inspections.get(inspection_id)
        if inspection["status"] == InspectionStatus.COMPLETED:
            row = await self.repository.get(f"{detections_path(inspection_id)}/{detection_id}")
            if row is not None:
                return Detection.model_validate(row)
        raise api_error(404, "detection_not_found")

    async def summary(self, inspection_id: str) -> InspectionSummary:
        async def read(transaction: Transaction) -> InspectionSummary:
            inspection = await self.inspections.get(inspection_id, reader=transaction)
            if inspection["status"] != InspectionStatus.COMPLETED:
                return summarize(inspection, [])
            rows = await transaction.list(detections_path(inspection_id), {}, MAX_FINDINGS, None)
            return summarize(inspection, [Detection.model_validate(row) for row in rows])

        return await self.repository.atomic(read)
