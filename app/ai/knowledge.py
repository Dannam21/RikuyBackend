from datetime import date
from pathlib import Path
from typing import Annotated

from pydantic import Field, HttpUrl, TypeAdapter, field_validator

from app.ai.schemas import Category
from app.modules.common import InputModel

DATA = Path(__file__).resolve().parents[2] / "data" / "knowledge"
Text = Annotated[str, Field(min_length=1, max_length=500)]


class KnowledgeSource(InputModel):
    source_id: Text
    source_institution: Text
    source_url: HttpUrl
    publication_date: date | None
    accessed_at: date

    @field_validator("source_url")
    @classmethod
    def require_official_url(cls, value: HttpUrl) -> HttpUrl:
        if value.scheme != "https" or value.host not in {"www.gob.pe", "www.digesa.minsa.gob.pe", "www.paho.org"}:
            raise ValueError("Se requiere una fuente oficial registrada")
        return value


class KnowledgeEntry(KnowledgeSource):
    knowledge_id: Text
    categories: Annotated[list[Category], Field(min_length=1)]
    environmental_condition: Text
    preventive_recommendation: Text
    limitations: Text


class Knowledge:
    def __init__(self, directory: Path = DATA) -> None:
        sources = TypeAdapter(list[KnowledgeSource]).validate_json((directory / "sources.json").read_bytes())
        entries = TypeAdapter(list[KnowledgeEntry]).validate_json((directory / "dengue_prevention.json").read_bytes())
        self.sources = {source.source_id: source for source in sources}
        self.entries = {entry.knowledge_id: entry for entry in entries}
        if len(sources) != len(self.sources) or len(entries) != len(self.entries):
            raise ValueError("Identificadores duplicados en la base preventiva")
        if not entries or any(entry.source_id not in self.sources for entry in entries):
            raise ValueError("Base preventiva vacía o con referencias desconocidas")
        source_fields = set(KnowledgeSource.model_fields)
        if any(
            entry.model_dump(include=source_fields) != self.sources[entry.source_id].model_dump()
            for entry in entries
        ):
            raise ValueError("La procedencia de una recomendación difiere del catálogo")

    def for_category(self, category: Category) -> list[KnowledgeEntry]:
        return [entry for entry in self.entries.values() if category in entry.categories]
