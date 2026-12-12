from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, StrictBool, StringConstraints, model_validator

from app.modules.common import InputModel

NoticeVersion = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]


class ConsentPurpose(StrEnum):
    LOCATION = "location_processing"
    IMAGES = "image_analysis"
    VIDEO = "video_analysis"
    LIVE = "live_camera_analysis"


class ConsentInput(InputModel):
    granted: StrictBool
    notice_version: NoticeVersion | None = None

    @model_validator(mode="after")
    def require_notice_when_granted(self) -> Self:
        if self.granted and self.notice_version is None:
            raise ValueError("Se requiere la versión del aviso")
        return self


class Consent(BaseModel):
    uid: str
    purpose: ConsentPurpose
    granted: bool
    notice_version: NoticeVersion
    granted_at: datetime | None
    revoked_at: datetime | None


class ConsentList(BaseModel):
    current_notice_version: NoticeVersion
    items: list[Consent]
