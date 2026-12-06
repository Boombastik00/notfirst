import re
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Story, StorySource, StoryTag, User, UserProfile
from app.models.enums import (
    PublicationStatus,
    StoryType,
    VerificationStatus,
)
from app.services.submissions import _checked, _checked_list

# официальная история авторки: после модерации становится проверенной биографией
# с подписью «авторка истории» и списком источников

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "",
    "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _slugify(title: str) -> str:
    text = title.lower()
    text = "".join(TRANSLIT.get(ch, ch) for ch in text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:60] or "story"


async def _unique_slug(db: AsyncSession, base: str) -> str:
    slug = base
    counter = 1
    while True:
        exists = (
            await db.execute(select(Story.id).where(Story.slug == slug))
        ).scalar_one_or_none()
        if exists is None:
            return slug
        counter += 1
        slug = f"{base}-{counter}"


async def submit_official(
    db: AsyncSession,
    user: User,
    *,
    title: str,
    text: str,
    sources: list[dict],
    field_tag_ids: list[int] | None = None,
    profession_tag_ids: list[int] | None = None,
    obstacle_tag_ids: list[int] | None = None,
    country_tag_id: int | None = None,
    age_tag_id: int | None = None,
    story_request_id: str | None = None,
    photo_urls: list[str] | None = None,
) -> Story:
    title = title.strip()
    text = text.strip()
    if not title or len(title) > 200:
        raise HTTPException(status_code=400, detail="нужен заголовок до 200 символов")
    if len(text) < 200:
        raise HTTPException(
            status_code=400, detail="официальная история должна быть подробнее, хотя бы 200 символов"
        )
    if len(text) > 50000:
        raise HTTPException(status_code=400, detail="история слишком длинная")

    clean_sources = []
    for source in sources:
        s_title = (source.get("title") or "").strip()
        s_url = (source.get("url") or "").strip() or None
        if not s_title:
            continue
        clean_sources.append({"title": s_title[:300], "url": s_url})
    if not clean_sources:
        raise HTTPException(
            status_code=400, detail="у официальной истории должен быть хотя бы один источник"
        )

    profile = await db.get(UserProfile, user.id)
    display_name = (profile.display_name if profile else None) or "авторка"

    # теги проверяем по тем же правилам что и пользовательские истории
    field_tag_ids = await _checked_list(db, field_tag_ids, "fields")
    profession_tag_ids = await _checked_list(db, profession_tag_ids, "professions")
    obstacle_tag_ids = await _checked_list(db, obstacle_tag_ids, "obstacles")
    country_tag_id = await _checked(db, country_tag_id, "countries")
    age_tag_id = await _checked(db, age_tag_id, "age_categories")

    story = Story(
        slug=await _unique_slug(db, _slugify(title)),
        title=title,
        woman_name=display_name,
        short_description=text[:200].rsplit(" ", 1)[0] + "…",
        full_text=text,
        story_type=StoryType.VERIFIED_BIOGRAPHY,
        verification_status=VerificationStatus.PENDING,
        # сначала текст попадает к редакторке, после правок — модераторше
        publication_status=PublicationStatus.EDITING,
        is_anonymous=False,
        country_tag_id=country_tag_id,
        age_tag_id=age_tag_id,
        created_by=user.id,
    )
    db.add(story)
    await db.flush()

    # сферы, профессии и сомнения — m2m-теги истории
    for tag_id in [*field_tag_ids, *profession_tag_ids, *obstacle_tag_ids]:
        db.add(StoryTag(story_id=story.id, tag_id=tag_id))

    for source in clean_sources:
        db.add(StorySource(story_id=story.id, **source))

    # если история пишется по заявке — связываем сразу, подпись появится на странице
    if story_request_id:
        from app.services import story_requests as story_requests_service

        try:
            parsed = UUID(story_request_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="некорректная заявка") from exc
        await story_requests_service.link_draft(db, story, parsed)

    # фотографии истории: до трёх, показываются после текста
    if photo_urls:
        from app.services import story_photos as story_photos_service

        await story_photos_service.add_story_photos(db, story.id, photo_urls)

    return story
