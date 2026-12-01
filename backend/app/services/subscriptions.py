from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Story, Subscription, User
from app.models.enums import PublicationStatus, VerificationStatus
from app.services import notifications as notifications_service


async def subscribe(db: AsyncSession, user_id: UUID, author_id: UUID) -> None:
    # на себя подписываться смысла нет
    if user_id == author_id:
        raise HTTPException(status_code=400, detail="на себя подписаться нельзя")
    author = await db.get(User, author_id)
    if author is None or author.is_banned:
        raise HTTPException(status_code=404, detail="авторка не найдена")

    existing = (
        await db.execute(
            select(Subscription).where(
                Subscription.user_id == user_id, Subscription.author_id == author_id
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        # повторная подписка безвредна и не плодит уведомлений
        return

    db.add(Subscription(user_id=user_id, author_id=author_id))
    try:
        # фиксация до коммита эндпоинта: конкурентный дубль всплывёт здесь,
        # а не 500-й на общем коммите
        await db.flush()
    except IntegrityError:
        # второй параллельный запрос успел первым — это та же идемпотентность
        await db.rollback()
        return

    # авторке приятно знать о новой подписчице
    from app.models import UserProfile

    profile = await db.get(UserProfile, user_id)
    await notifications_service.create(
        db,
        author_id,
        notifications_service.KIND_NEW_SUBSCRIBER,
        {
            "actor_name": (profile.display_name if profile else None) or "пользовательница",
            "actor_id": str(user_id),
        },
    )


async def unsubscribe(db: AsyncSession, user_id: UUID, author_id: UUID) -> None:
    # повторное отписывание не ошибка
    existing = (
        await db.execute(
            select(Subscription).where(
                Subscription.user_id == user_id, Subscription.author_id == author_id
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        await db.delete(existing)


async def subscription_ids(db: AsyncSession, user_id: UUID) -> list[UUID]:
    rows = (
        await db.execute(
            select(Subscription.author_id).where(Subscription.user_id == user_id)
        )
    ).scalars().all()
    return list(rows)


async def subscriptions_list(db: AsyncSession, user_id: UUID) -> list[dict]:
    # мои подписки: карточки авторок без всяких счётчиков
    from app.models import UserProfile

    rows = (
        await db.execute(
            select(Subscription.author_id, UserProfile.display_name, UserProfile.avatar_url)
            .outerjoin(UserProfile, UserProfile.user_id == Subscription.author_id)
            .where(Subscription.user_id == user_id)
            .order_by(Subscription.created_at.desc())
        )
    ).all()
    return [
        {
            "id": str(author_id),
            "display_name": name or "пользовательница",
            "avatar_url": avatar,
        }
        for author_id, name, avatar in rows
    ]


async def subscriptions_feed(db: AsyncSession, user_id: UUID, limit: int = 20) -> list[dict]:
    # свежие истории авторок из подписок, обычным sql-запросом без скоринга
    author_ids = await subscription_ids(db, user_id)
    if not author_ids:
        return []

    stories = (
        await db.execute(
            select(Story)
            .where(
                Story.created_by.in_(author_ids),
                Story.publication_status == PublicationStatus.PUBLISHED,
                Story.verification_status == VerificationStatus.VERIFIED,
            )
            .order_by(Story.published_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    if not stories:
        return []

    from app.services.stories import _join_names, professions_by_story

    tag_ids = {s.country_tag_id for s in stories}
    tag_ids.discard(None)
    names: dict = {}
    if tag_ids:
        from app.models import Tag

        rows = (await db.execute(select(Tag.id, Tag.name_ru).where(Tag.id.in_(tag_ids)))).all()
        names = dict(rows)

    professions = await professions_by_story(db, [s.id for s in stories])
    return [
        {
            "slug": s.slug,
            "title": s.title,
            "woman_name": s.woman_name,
            "short_description": s.short_description,
            "story_type": s.story_type.value,
            "is_anonymous": s.is_anonymous,
            "published_at": s.published_at,
            "country": names.get(s.country_tag_id),
            "profession": _join_names(professions.get(s.id)),
        }
        for s in stories
    ]
