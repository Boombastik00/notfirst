from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Story, StoryThank, Tag
from app.models.enums import PublicationStatus, VerificationStatus
from app.services import notifications as notifications_service
from app.services.stories import _join_names, professions_by_story

PUBLISHED_FILTER = (
    Story.publication_status == PublicationStatus.PUBLISHED,
    Story.verification_status == VerificationStatus.VERIFIED,
)


async def _published_story(db: AsyncSession, slug: str) -> Story:
    story = (
        await db.execute(select(Story).where(Story.slug == slug, *PUBLISHED_FILTER))
    ).scalar_one_or_none()
    if story is None:
        raise HTTPException(status_code=404, detail="история не найдена")
    return story


async def add_thank(db: AsyncSession, user_id: UUID, slug: str) -> None:
    # тихая радость авторке: без счётчиков наружу, повтор не ошибка
    story = await _published_story(db, slug)

    existing = (
        await db.execute(
            select(StoryThank).where(
                StoryThank.user_id == user_id, StoryThank.story_id == story.id
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return

    db.add(StoryThank(user_id=user_id, story_id=story.id))
    try:
        await db.flush()
    except IntegrityError:
        # параллельный дубль уже поблагодарил — идемпотентно молчим
        await db.rollback()
        return

    # авторке приятно, но только один раз и не себе
    if story.created_by is not None and story.created_by != user_id:
        from app.models import UserProfile

        profile = await db.get(UserProfile, user_id)
        await notifications_service.create(
            db,
            story.created_by,
            notifications_service.KIND_STORY_THANKS,
            {
                "slug": story.slug,
                "title": story.title,
                "actor_name": (profile.display_name if profile else None) or "пользовательница",
            },
        )


async def thanked_slugs(db: AsyncSession, user_id: UUID) -> list[str]:
    # слаги которые поблагодарила сама пользовательница: для начального
    # состояния кнопки на страницах историй
    rows = (
        await db.execute(
            select(Story.slug).join(StoryThank, StoryThank.story_id == Story.id).where(
                StoryThank.user_id == user_id
            )
        )
    ).scalars().all()
    return list(rows)


async def author_thanks(db: AsyncSession, author_id: UUID) -> dict:
    # какие истории авторки поблагодарили: видно только ей самой
    stories = (
        (
            await db.execute(
                select(Story)
                .where(Story.created_by == author_id, *PUBLISHED_FILTER)
                .order_by(Story.published_at.desc())
            )
        )
        .scalars()
        .all()
    )
    if not stories:
        return {"items": [], "thanks_count": 0}

    story_ids = [s.id for s in stories]
    thanks_rows = (
        await db.execute(
            select(StoryThank.story_id, func.count())
            .where(StoryThank.story_id.in_(story_ids))
            .group_by(StoryThank.story_id)
        )
    ).all()
    counts = dict(thanks_rows)

    # названия страны для карточек
    tag_ids = {s.country_tag_id for s in stories}
    tag_ids.discard(None)
    names: dict = {}
    if tag_ids:
        rows = (await db.execute(select(Tag.id, Tag.name_ru).where(Tag.id.in_(tag_ids)))).all()
        names = dict(rows)

    professions = await professions_by_story(db, story_ids)
    items = [
        {
            "slug": s.slug,
            "title": s.title,
            "woman_name": s.woman_name,
            "short_description": s.short_description,
            "story_type": s.story_type.value,
            "is_anonymous": s.is_anonymous,
            "country": names.get(s.country_tag_id),
            "profession": _join_names(professions.get(s.id)),
            "thanks": counts.get(s.id, 0),
        }
        for s in stories
    ]
    return {"items": items, "thanks_count": sum(counts.values())}
