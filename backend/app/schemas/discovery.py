from datetime import datetime

from pydantic import BaseModel, Field


class StoryCardFull(BaseModel):
    slug: str
    title: str
    woman_name: str
    short_description: str
    full_text: str
    story_type: str
    is_anonymous: bool
    country: str | None = None
    profession: str | None = None


class MatchReason(BaseModel):
    dimension: str
    text: str
    tag: str | None = None


class FeedItem(BaseModel):
    story: StoryCardFull
    match_reasons: list[MatchReason] = []
    random: bool = False


class RecommendationOut(BaseModel):
    story: StoryCardFull | None = None
    match_reasons: list[MatchReason] = []
    random: bool = False
    feed: list[FeedItem] = []


class DailyOut(BaseModel):
    story: StoryCardFull


class SubmitStoryIn(BaseModel):
    text: str = Field(min_length=1, max_length=15000)
    title: str | None = Field(default=None, max_length=200)
    # можно несколько: сферы, профессии и сомнения героини
    field_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    profession_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    obstacle_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    # согласие на публикацию и распространение сведений из истории, без него не публикуем
    consent_publication: bool = False


class OfficialSourceIn(BaseModel):
    title: str = Field(max_length=300)
    url: str | None = Field(default=None, max_length=1000)


class SubmitOfficialIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=200, max_length=50000)
    sources: list[OfficialSourceIn] = Field(default_factory=list)
    # можно несколько: сферы, профессии и сомнения героини
    field_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    profession_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    obstacle_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    # страна и возрастная категория героини — участвуют в подборе
    country_tag_id: int | None = None
    age_tag_id: int | None = None
    # если история пишется по заявке пользовательницы
    story_request_id: str | None = None


class ModerationUpdateIn(BaseModel):
    # модераторша может поправить теги перед публикацией если авторка ошиблась
    field_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    profession_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    obstacle_tag_ids: list[int] = Field(default_factory=list, max_length=10)
    country_tag_id: int | None = None
    age_tag_id: int | None = None


class ModerationRejectIn(BaseModel):
    # причина отказа дойдёт до писательницы в уведомлении
    reason: str = Field(min_length=1, max_length=500)


class PendingStoryOut(BaseModel):
    id: str
    slug: str
    title: str
    text: str
    created_by: str | None = None
    created_at: datetime
    story_type: str = "community_story"
    sources: list[dict] = []
    # теги авторки: модераторша видит и может поправить при публикации
    field_tag_ids: list[int] = []
    profession_tag_ids: list[int] = []
    obstacle_tag_ids: list[int] = []
    country_tag_id: int | None = None
    age_tag_id: int | None = None
    # правки редакторки: заметка для модераторши
    editor_note: str | None = None
    edited_by: str | None = None
