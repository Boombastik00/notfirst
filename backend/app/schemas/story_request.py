from datetime import datetime

from pydantic import BaseModel, Field


class StoryRequestIn(BaseModel):
    heroine_name: str = Field(min_length=1, max_length=200)
    profession_tag_id: int | None = None
    age_tag_id: int | None = None
    country_tag_id: int | None = None
    obstacle_tag_id: int | None = None
    note: str | None = Field(default=None, max_length=1000)


class StoryRequestAuthorOut(BaseModel):
    id: str
    display_name: str


class StoryRequestOut(BaseModel):
    id: str
    heroine_name: str
    profession: str | None = None
    age: str | None = None
    country: str | None = None
    obstacle: str | None = None
    # теги-ид для подстановки в форму написания
    profession_tag_id: int | None = None
    age_tag_id: int | None = None
    country_tag_id: int | None = None
    obstacle_tag_id: int | None = None
    note: str | None = None
    status: str
    story_id: str | None = None
    author: StoryRequestAuthorOut
    created_at: datetime
    story: dict | None = None
