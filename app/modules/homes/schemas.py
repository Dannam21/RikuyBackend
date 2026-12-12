from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator
from pydantic.json_schema import SkipJsonSchema

from app.modules.common import InputModel, Name, PatchModel, ResourceId

HousingType = Literal["house", "apartment", "other"]
HouseholdSize = Annotated[int, Field(strict=True, ge=1, le=100)]


class HomeInput(InputModel):
    name: Name
    housing_type: HousingType
    household_size: HouseholdSize | None = None


class HomePatch(PatchModel):
    name: Name | SkipJsonSchema[None] = None
    housing_type: HousingType | SkipJsonSchema[None] = None
    household_size: HouseholdSize | None = None

    @field_validator("name", "housing_type")
    @classmethod
    def require_non_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("El campo no admite null")
        return value


class Home(BaseModel):
    id: ResourceId
    owner_uid: str
    name: Name
    housing_type: HousingType
    district_code: str | None
    household_size: HouseholdSize | None
    status: Literal["active", "archived"]
    created_at: datetime
    updated_at: datetime
