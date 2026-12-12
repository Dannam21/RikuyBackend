from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.common import InputModel

FindingStatus = Literal["with_water", "uncovered", "uncertain"]
AnalysisContext = Literal["inspection", "flood"]
VerificationResult = Literal["corrected", "not_corrected", "needs_review"]
MimeType = Literal["image/jpeg", "image/png", "image/webp"]
ImageBase64 = Annotated[str, StringConstraints(min_length=16, max_length=60_000_000)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Explanation = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
Coordinate = Annotated[int, Field(ge=0, le=1000)]
MAX_FINDINGS = 6
STATUS_PRIORITY = {"with_water": 0, "uncovered": 1, "uncertain": 2}


class AnalyzeInput(InputModel):
    image_base64: ImageBase64
    mime_type: MimeType
    context: AnalysisContext = "inspection"


class VerifyInput(InputModel):
    before_image_base64: ImageBase64
    after_image_base64: ImageBase64
    mime_type: MimeType


def valid_box(box: list[int] | None) -> list[int] | None:
    if box is not None and (len(box) != 4 or box[0] >= box[2] or box[1] >= box[3]):
        raise ValueError("box debe ser [ymin, xmin, ymax, xmax] con mínimos menores que máximos")
    return box


class ModelFinding(BaseModel):
    """Hallazgo tal como lo devuelve el modelo, validado antes de usarlo."""

    model_config = ConfigDict(extra="ignore")
    object: ShortText
    status: FindingStatus
    explanation: Explanation
    box: list[Coordinate] | None = None

    @model_validator(mode="after")
    def check_box(self) -> Self:
        valid_box(self.box)
        return self


class ModelAnalysis(BaseModel):
    model_config = ConfigDict(extra="ignore")
    findings: list[ModelFinding] = Field(max_length=12)
    summary: Summary


class ModelVerification(ModelAnalysis):
    result: VerificationResult


class Finding(BaseModel):
    id: Annotated[str, StringConstraints(pattern=r"^f[1-6]$")]
    object: ShortText
    status: FindingStatus
    explanation: Explanation
    box: list[Coordinate] | None = None


class AnalysisResponse(BaseModel):
    findings: list[Finding] = Field(max_length=MAX_FINDINGS)
    summary: Summary
    model: str
    ai_generated: bool


class VerificationResponse(AnalysisResponse):
    result: VerificationResult


class InspectionReport(BaseModel):
    """Reporte estructurado persistido. Nunca contiene imágenes ni respuestas crudas."""

    id: str
    kind: Literal["analysis", "verification"]
    context: AnalysisContext | None = None
    result: VerificationResult | None = None
    findings: list[Finding]
    summary: Summary
    model: str
    created_at: datetime


def rank(findings: list[ModelFinding]) -> list[Finding]:
    ordered = sorted(findings, key=lambda finding: STATUS_PRIORITY[finding.status])[:MAX_FINDINGS]
    return [Finding(id=f"f{index}", **finding.model_dump()) for index, finding in enumerate(ordered, start=1)]


# Esquema de salida enviado a Gemini (subconjunto de JSON Schema admitido por la API).
FINDING_SCHEMA = {
    "type": "object",
    "properties": {
        "object": {"type": "string", "description": "Nombre corto del recipiente u objeto"},
        "status": {"type": "string", "enum": ["with_water", "uncovered", "uncertain"]},
        "explanation": {"type": "string", "description": "Una frase sencilla con lo que se ve"},
        "box": {
            "type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 1000},
            "minItems": 4, "maxItems": 4, "description": "[ymin, xmin, ymax, xmax] de 0 a 1000",
        },
    },
    "required": ["object", "status", "explanation"],
}
ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "findings": {"type": "array", "items": FINDING_SCHEMA, "maxItems": MAX_FINDINGS},
        "summary": {"type": "string"},
    },
    "required": ["findings", "summary"],
}
VERIFICATION_SCHEMA = {
    "type": "object",
    "properties": {
        "result": {"type": "string", "enum": ["corrected", "not_corrected", "needs_review"]},
        **ANALYSIS_SCHEMA["properties"],
    },
    "required": ["result", "findings", "summary"],
}
