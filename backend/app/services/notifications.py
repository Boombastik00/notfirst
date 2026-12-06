from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification

# виды событий: первые четыре уже случаются, последние три включатся
# когда появятся подписки и комментарии
KIND_STORY_PUBLISHED = "story_published"
KIND_STORY_REJECTED = "story_rejected"
KIND_BADGE_GRANTED = "badge_granted"
KIND_STORY_FAVORITED = "story_favorited"
KIND_STORY_THANKS = "story_thanks"
# заделы на будущие фазы
KIND_NEW_SUBSCRIBER = "new_subscriber"
KIND_NEW_FROM_SUBSCRIPTION = "new_from_subscription"
KIND_COMMENT_REPLY = "comment_reply"
KIND_COMMENT_LIKED = "comment_liked"
# история написана по заявке пользовательницы
KIND_IDEA_PUBLISHED = "idea_published"


async def create(db: AsyncSession, user_id: UUID, kind: str, payload: dict | None) -> None:
    # событие в журнале владелицы, создаётся в общей транзакции с причиной
    db.add(Notification(user_id=user_id, kind=kind, payload=payload))


async def list_notifications(db: AsyncSession, user_id: UUID, limit: int = 30) -> list[dict]:
    rows = (
        await db.execute(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
        )
    ).scalars().all()

    # аватарки авторок событий: подтягиваем по actor_id из payload
    actor_ids = {
        item
        for n in rows
        if (item := (n.payload or {}).get("actor_id"))
    }
    avatars: dict[str, str] = {}
    if actor_ids:
        from app.models.user import UserProfile

        avatar_rows = (
            await db.execute(
                select(UserProfile.user_id, UserProfile.avatar_url).where(
                    UserProfile.user_id.in_(actor_ids)
                )
            )
        ).all()
        avatars = {str(uid): url for uid, url in avatar_rows if url}

    return [
        {
            "id": n.id,
            "kind": n.kind,
            "payload": n.payload,
            "created_at": n.created_at,
            "read_at": n.read_at,
            "actor_avatar": avatars.get((n.payload or {}).get("actor_id")),
        }
        for n in reversed(rows)
    ]


async def unread_count(db: AsyncSession, user_id: UUID) -> int:
    return (
        await db.execute(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        )
    ).scalar_one()


async def mark_read(db: AsyncSession, user_id: UUID, notification_id: int) -> bool:
    result = await db.execute(
        update(Notification)
        .where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
            Notification.read_at.is_(None),
        )
        .values(read_at=datetime.now(UTC))
    )
    return result.rowcount > 0


async def mark_all_read(db: AsyncSession, user_id: UUID) -> int:
    result = await db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    return result.rowcount


async def delete_all(db: AsyncSession, user_id: UUID) -> int:
    # полная очистка журнала: новые события начнут копиться с нуля
    result = await db.execute(
        delete(Notification).where(Notification.user_id == user_id)
    )
    return result.rowcount
