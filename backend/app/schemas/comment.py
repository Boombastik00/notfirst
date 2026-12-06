from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CommentCreateIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    parent_id: UUID | None = None


class CommentOut(BaseModel):
    id: str
    story_id: str
    parent_id: str | None = None
    user_id: str
    display_name: str
    avatar_url: str | None = None
    text: str | None = None
    photo_url: str | None = None
    is_deleted: bool
    created_at: datetime


class CommentListOut(BaseModel):
    items: list[CommentOut]
    total: int
