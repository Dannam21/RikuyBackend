from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.common import InputModel

Ubigeo = Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]
PostKind = Literal["tip", "post"]
Status = Literal["published", "pending", "rejected"]
Flag = Literal["health_note"]
NoticeType = Literal["cleanup", "fumigation", "brigade", "other"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]
PostText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
CommentText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
Sector = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
NoticeText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]


class PostInput(InputModel):
    kind: PostKind
    title: Title | None = None
    text: PostText
    ubigeo: Ubigeo | None = None


class Post(BaseModel):
    id: str
    kind: PostKind
    title: str | None
    text: str
    author_alias: str
    created_at: datetime
    likes: int
    liked_by_me: bool
    comments: int
    flags: list[Flag]
    status: Status
    mine: bool


class LikeResult(BaseModel):
    likes: int
    liked: bool


class CommentInput(InputModel):
    text: CommentText


class Comment(BaseModel):
    id: str
    post_id: str
    text: str
    author_alias: str
    created_at: datetime
    flags: list[Flag]
    status: Status
    mine: bool


class NoticeInput(InputModel):
    ubigeo: Ubigeo
    type: NoticeType
    date: date
    sector: Sector
    text: NoticeText


class Notice(BaseModel):
    id: str
    ubigeo: str
    type: NoticeType
    date: date
    sector: str
    text: str
    author_alias: str
    created_at: datetime


class Stats(BaseModel):
    """Conteos agregados. En un distrito, los valores menores que 5 se devuelven como null."""

    members: int | None
    posts: int | None
    homes_with_clean_room: int | None
    criaderos_eliminados: int | None
    updated_at: datetime | None


class ImpactInput(InputModel):
    ubigeo: Ubigeo | None = None
    criaderos_delta: int = Field(ge=0, le=20)
    clean_rooms: int = Field(ge=0, le=20)


class JoinInput(InputModel):
    ubigeo: Ubigeo | None = None


class Membership(BaseModel):
    member: bool
    role: str
    can_moderate: bool
    moderation_ubigeo: str | None


class ReviewInput(InputModel):
    decision: Literal["approve", "reject"]


class PendingItem(BaseModel):
    id: str
    type: Literal["post", "comment"]
    kind: PostKind | None
    title: str | None
    text: str
    author_alias: str
    created_at: datetime
    flags: list[Flag]
    ubigeo: str | None
    ai_reason: str | None


class ModerationQueue(BaseModel):
    items: list[PendingItem]
