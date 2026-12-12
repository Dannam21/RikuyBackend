from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl

from app.ai.schemas import Category, Priority, Region
from app.modules.common import ResourceId
from app.modules.inspections.schemas import FindingClassification, InspectionMode, InspectionStatus


class Recommendation(BaseModel):
    kind: Literal["preventive_action", "review", "positive", "capture_again"]
    text: str
    knowledge_id: str | None = None
    source_id: str | None = None
    source_institution: str | None = None
    source_url: HttpUrl | None = None


class Detection(BaseModel):
    id: ResourceId = Field(description="Identificador de la detección")
    inspection_id: ResourceId
    home_id: ResourceId
    room_id: ResourceId | None
    classification: FindingClassification
    category: Category
    object_name: str
    observation: str
    visible_evidence: str
    priority: Priority
    uncertainty_reason: str | None
    recommendation: Recommendation
    knowledge_source_ids: list[str]
    image_index: Annotated[int, Field(ge=0)] | None
    timestamp_seconds: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None
    timestamp_is_approximate: bool
    region: Region | None
    created_at: datetime
    model_version: str
    prompt_version: str


class InspectionSummary(BaseModel):
    inspection_id: ResourceId
    home_id: ResourceId
    room_id: ResourceId | None
    mode: InspectionMode
    status: InspectionStatus
    created_at: datetime
    completed_at: datetime | None
    total_findings: int
    potential_breeding_sites_count: int
    needs_review_count: int
    no_visible_risk_count: int
    insufficient_evidence_count: int
    priority_observations: list[Detection]
    recommendations: list[Recommendation]
    limitations: list[str]
