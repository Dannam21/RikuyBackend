from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.modules.common import InputModel

Latitude = Annotated[float, Field(strict=True, ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(strict=True, ge=-180, le=180, allow_inf_nan=False)]
Accuracy = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class LocationInput(InputModel):
    latitude: Latitude
    longitude: Longitude
    accuracy_meters: Accuracy | None = None
    source: Literal["gps", "manual"]
    captured_at: AwareDatetime | None = None


class Location(BaseModel):
    latitude: Latitude
    longitude: Longitude
    accuracy_meters: Accuracy | None
    source: Literal["gps", "manual"]
    district_code: str | None
    district_status: Literal["pending", "resolved"]
    captured_at: datetime
