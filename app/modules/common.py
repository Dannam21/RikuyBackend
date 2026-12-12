from datetime import UTC, datetime
from typing import Annotated, Generic, Self, TypeVar
from uuid import uuid4

from fastapi import Query
from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.infrastructure.firestore.repository import Document

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ResourceId = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
Limit = Annotated[int, Query(ge=1, le=50)]
Cursor = Annotated[ResourceId | None, Query()]
Model = TypeVar("Model", bound=BaseModel)


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class PatchModel(InputModel):
    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Se requiere al menos un campo")
        return self


class Page(BaseModel, Generic[Model]):
    items: list[Model]
    next_cursor: ResourceId | None


def utc_now() -> datetime:
    return datetime.now(UTC)


def resource_id() -> str:
    return uuid4().hex


def page(model: type[Model], rows: list[Document], limit: int) -> Page[Model]:
    entries = rows[:limit]
    return Page[model](
        items=[model.model_validate(row) for row in entries],
        next_cursor=entries[-1]["id"] if len(rows) > limit else None,
    )
