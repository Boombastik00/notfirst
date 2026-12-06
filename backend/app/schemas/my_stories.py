from datetime import datetime

from pydantic import BaseModel


class MyStoryCardOut(BaseModel):
    slug: str
    title: str
    short_description: str
    story_type: str
    verification_status: str
    publication_status: str
    created_at: datetime
    country: str | None = None
    profession: str | None = None
    # пометка для редакторки: история отредактирована ею
    edited_by_me: bool = False


class MyStoriesOut(BaseModel):
    items: list[MyStoryCardOut]
    total: int
