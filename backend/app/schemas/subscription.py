from datetime import datetime

from pydantic import BaseModel


class SubscriptionCardOut(BaseModel):
    id: str
    display_name: str
    avatar_url: str | None = None


class SubscriptionsListOut(BaseModel):
    items: list[SubscriptionCardOut]


class SubscriptionStoryOut(BaseModel):
    slug: str
    title: str
    woman_name: str
    short_description: str
    story_type: str
    is_anonymous: bool
    published_at: datetime | None = None
    country: str | None = None
    profession: str | None = None
