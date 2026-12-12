from dataclasses import dataclass

from pydantic import ValidationError

from app.ai.knowledge import Knowledge
from app.ai.schemas import ModelFinding, ModelReport
from app.core.errors import api_error
from app.modules.detections.schemas import Recommendation

OBJECT_NAMES = {
    "water_storage_container": "Depósito de agua", "bucket": "Balde", "tire": "Llanta",
    "flowerpot": "Maceta", "vase": "Florero", "bottle": "Botella",
    "animal_water_container": "Bebedero de animales", "gutter": "Canaleta",
    "standing_water": "Área con agua", "uncovered_container": "Recipiente abierto",
    "covered_container": "Recipiente con tapa", "discarded_object": "Objeto en desuso",
    "drainage": "Desagüe", "other": "Área u objeto sin identificar",
}
EVIDENCE_TEXT = {
    "visible_water": "Se aprecia una posible acumulación de agua.",
    "interior_hidden": "El interior queda fuera de vista.",
    "possibly_uncovered": "La abertura parece expuesta, con visibilidad limitada.",
    "appears_covered": "La abertura parece cubierta en la toma.",
    "no_standing_water_visible": "En esta vista no se aprecia agua acumulada.",
    "dark": "La iluminación limita la revisión.",
    "blurred": "El desenfoque limita la revisión.",
    "distant": "La distancia limita la revisión.",
    "partial": "La vista es parcial.",
}
CLASS_EVIDENCE = {
    "potential_breeding_site": {"visible_water"},
    "needs_review": {"interior_hidden", "possibly_uncovered"},
    "no_visible_risk": {"appears_covered", "no_standing_water_visible"},
    "insufficient_evidence": {"dark", "blurred", "distant", "partial"},
}
PRIORITIES = {
    "potential_breeding_site": "high", "needs_review": "medium",
    "no_visible_risk": "not_applicable", "insufficient_evidence": "not_applicable",
}


@dataclass(frozen=True)
class ValidatedFinding:
    record: ModelFinding
    recommendation: Recommendation


def validate_report(
    raw: str, knowledge: Knowledge, *, images: int, duration: float | None,
) -> tuple[list[ValidatedFinding], list[str]]:
    try:
        report = ModelReport.model_validate_json(raw)
    except ValidationError:
        raise api_error(502, "gemini_invalid_response") from None
    validated: list[ValidatedFinding] = []
    for row in report.findings:
        if row.evidence not in CLASS_EVIDENCE[row.classification]:
            raise api_error(502, "gemini_invalid_response")
        if duration is None:
            if row.image_index is None or row.image_index >= images or row.timestamp_seconds is not None:
                raise api_error(502, "gemini_invalid_response")
        elif row.image_index is not None or (row.timestamp_seconds is not None and row.timestamp_seconds >= duration):
            raise api_error(502, "gemini_invalid_response")
        options = knowledge.for_category(row.category)
        entry = knowledge.entries.get(row.knowledge_id) if row.knowledge_id else None
        if row.knowledge_id is not None and (entry is None or entry not in options):
            raise api_error(502, "gemini_unknown_source")
        recommendation = _recommend(row, knowledge, entry or (options[0] if options else None))
        if not any(_is_duplicate(row, prior.record) for prior in validated):
            validated.append(ValidatedFinding(row, recommendation))
    limitations = ["Las observaciones se limitan al material recibido y requieren revisión humana."]
    limitations.extend(EVIDENCE_TEXT[key] for key in dict.fromkeys(report.limitations))
    return validated, limitations


def _recommend(row, knowledge, entry) -> Recommendation:
    if row.classification == "needs_review":
        return Recommendation(kind="review", text="Revisa el objeto desde un ángulo más cercano y seguro.")
    if row.classification == "insufficient_evidence":
        return Recommendation(kind="capture_again", text="Obtén una toma más clara, cercana y bien iluminada.")
    if row.classification == "no_visible_risk":
        return Recommendation(kind="positive", text="Mantén la condición favorable y vuelve a revisar el área.")
    if entry is None:
        return Recommendation(kind="review", text="Revisa de cerca si se ha acumulado agua.")
    source = knowledge.sources[entry.source_id]
    return Recommendation(
        kind="preventive_action", text=entry.preventive_recommendation, knowledge_id=entry.knowledge_id,
        source_id=source.source_id, source_institution=source.source_institution, source_url=source.source_url,
    )


def _is_duplicate(row: ModelFinding, previous: ModelFinding) -> bool:
    if row.region is None or (
        row.region, row.category, row.classification, row.evidence
    ) != (
        previous.region, previous.category, previous.classification, previous.evidence
    ):
        return False
    if row.image_index is not None:
        return row.image_index == previous.image_index
    return (
        row.timestamp_seconds is not None and previous.timestamp_seconds is not None
        and abs(row.timestamp_seconds - previous.timestamp_seconds) <= 2
    )
