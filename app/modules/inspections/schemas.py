from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

from app.modules.analysis.schemas import InspectionReport
from app.modules.common import InputModel, ResourceId


class InspectionMode(StrEnum):
    IMAGES = "images"
    VIDEO = "video"
    LIVE = "live"


class InspectionStatus(StrEnum):
    CREATED = "created"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


FindingClassification = Literal[
    "potential_breeding_site", "needs_review", "no_visible_risk", "insufficient_evidence",
]


class InspectionInput(InputModel):
    home_id: ResourceId
    room_id: ResourceId | None = None
    mode: InspectionMode


class InspectionAction(InputModel):
    pass


InspectionResult = Literal["clean", "pending_actions"]


class CompleteInput(InputModel):
    result: InspectionResult | None = None


class Inspection(BaseModel):
    id: ResourceId
    owner_uid: str
    home_id: ResourceId
    room_id: ResourceId | None
    mode: InspectionMode
    status: InspectionStatus
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime
    findings_count: int
    result: InspectionResult | None = None
    latest_report: InspectionReport | None = None
