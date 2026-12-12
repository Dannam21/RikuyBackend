from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.modules.common import InputModel, Name


class ProfileInput(InputModel):
    display_name: Name


class UserProfile(BaseModel):
    uid: str
    display_name: Name
    role: Literal["resident", "health_promoter", "municipal", "admin"]
    status: Literal["active", "disabled"]
    created_at: datetime
    updated_at: datetime
