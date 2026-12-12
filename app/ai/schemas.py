from typing import Annotated, Literal

from pydantic import Field

from app.modules.common import InputModel
from app.modules.inspections.schemas import FindingClassification

Category = Literal[
    "water_storage_container", "bucket", "tire", "flowerpot", "vase", "bottle",
    "animal_water_container", "gutter", "standing_water", "uncovered_container",
    "covered_container", "discarded_object", "drainage", "other",
]
Priority = Literal["high", "medium", "low", "not_applicable"]
Evidence = Literal[
    "visible_water", "interior_hidden", "possibly_uncovered", "appears_covered",
    "no_standing_water_visible", "dark", "blurred", "distant", "partial",
]
Region = Literal["top_left", "top_right", "center", "bottom_left", "bottom_right"]
MAX_FINDINGS = 20


class ModelFinding(InputModel):
    classification: FindingClassification
    category: Category
    evidence: Evidence
    region: Region | None
    image_index: Annotated[int, Field(strict=True, ge=0)] | None
    timestamp_seconds: Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)] | None
    knowledge_id: Annotated[str, Field(pattern=r"^[a-z0-9_]{1,40}$")] | None


class ModelReport(InputModel):
    findings: Annotated[list[ModelFinding], Field(max_length=MAX_FINDINGS)]
    limitations: Annotated[list[Literal["dark", "blurred", "distant", "partial"]], Field(max_length=4)]
