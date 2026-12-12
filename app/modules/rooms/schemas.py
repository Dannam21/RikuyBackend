from datetime import datetime
from typing import Literal

from pydantic import BaseModel, field_validator
from pydantic.json_schema import SkipJsonSchema

from app.modules.common import InputModel, Name, PatchModel, ResourceId

RoomType = Literal[
    "kitchen", "bathroom", "bedroom", "living_room", "patio", "garden", "laundry",
    "rooftop", "water_storage", "other",
]


class RoomInput(InputModel):
    name: Name
    room_type: RoomType


class RoomPatch(PatchModel):
    name: Name | SkipJsonSchema[None] = None
    room_type: RoomType | SkipJsonSchema[None] = None

    @field_validator("name", "room_type")
    @classmethod
    def require_non_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("El campo no admite null")
        return value


class Room(BaseModel):
    id: ResourceId
    home_id: ResourceId
    name: Name
    room_type: RoomType
    status: Literal["active", "archived"]
    created_at: datetime
    updated_at: datetime
