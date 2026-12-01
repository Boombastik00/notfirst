from pydantic import BaseModel


class ThankStoryOut(BaseModel):
    slug: str
    title: str
    woman_name: str
    short_description: str
    story_type: str
    is_anonymous: bool
    country: str | None = None
    profession: str | None = None
    thanks: int


class AuthorThanksOut(BaseModel):
    items: list[ThankStoryOut]
    thanks_count: int
