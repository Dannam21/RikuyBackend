from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.modules.common import InputModel

Ubigeo = Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
AnswerMode = Literal["generated", "extractive", "referral", "no_coverage"]
ModelStatus = Literal["disabled", "used", "unavailable", "rejected_output", "not_needed"]


class GuidanceQuestion(InputModel):
    question: Question
    ubigeo: Ubigeo | None = None


class SourceReference(BaseModel):
    chunk_id: str
    title: str
    document: str
    code: str
    issuer: str
    section: str
    pages: list[int]
    published: str
    url: str


class YearCount(BaseModel):
    year: int
    total: int
    confirmed: int
    probable: int
    without_warning_signs: int
    with_warning_signs: int
    severe: int


class WeeklySeries(BaseModel):
    year: int
    weeks: list[int]


class DatasetSource(BaseModel):
    name: str
    file_sha256: str
    processed_at: str
    year_range: list[int]
    methodology: str
    limitations: str


class DistrictMatch(BaseModel):
    ubigeo: str
    district: str
    province: str
    department: str


class DistrictSummary(BaseModel):
    ubigeo: str
    department: str
    province: str
    district: str
    latest_year: int | None
    latest_year_total: int
    previous_year_total: int
    dataset: DatasetSource


class DistrictStats(BaseModel):
    ubigeo: str
    department: str
    province: str
    district: str
    yearly: list[YearCount]
    weekly: list[WeeklySeries]
    dataset: DatasetSource


class GuidanceAnswer(BaseModel):
    mode: AnswerMode
    answer: str
    ai_generated: bool
    model_status: ModelStatus
    sources: list[SourceReference]
    district: DistrictSummary | None
    notice: str
