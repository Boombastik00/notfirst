from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Comment, Story, UserProfile
from app.models.enums import PublicationStatus, VerificationStatus
from app.services import notifications as notifications_service
from app.services import photos as photos_service

MAX_COMMENTS = 100


async def _published_story(db: AsyncSession, slug: str) -> Story:
    story = (
        await db.execute(
            select(Story).where(
                Story.slug == slug,
                Story.publication_status == PublicationStatus.PUBLISHED,
                Story.verification_status == VerificationStatus.VERIFIED,
            )
        )
    ).scalar_one_or_none()
    if story is None:
        raise HTTPException(status_code=404, detail="история не найдена")
    return story


async def list_comments(db: AsyncSession, slug: str) -> dict:
    # публичное чтение: последние 100 в хронологическом порядке
    story = await _published_story(db, slug)

    rows = (
        await db.execute(
            select(Comment, UserProfile.display_name, UserProfile.avatar_url)
            .outerjoin(UserProfile, UserProfile.user_id == Comment.user_id)
            .where(Comment.story_id == story.id)
            .order_by(Comment.created_at.desc())
            .limit(MAX_COMMENTS)
        )
    ).all()

    items = [
        {
            "id": str(comment.id),
            "story_id": str(comment.story_id),
            "parent_id": str(comment.parent_id) if comment.parent_id else None,
            "user_id": str(comment.user_id),
            "display_name": (name or "пользовательница"),
            "avatar_url": avatar if not comment.is_deleted else None,
            # удалённый комментарий текста не содержит
            "text": None if comment.is_deleted else comment.text,
            "photo_url": None if comment.is_deleted else comment.photo_url,
            "is_deleted": comment.is_deleted,
            "created_at": comment.created_at,
        }
        for comment, name, avatar in reversed(rows)
    ]
    return {"items": items, "total": len(items)}


async def add_comment(
    db: AsyncSession,
    user_id: UUID,
    slug: str,
    text: str,
    parent_id: UUID | None,
    photo_url: str | None = None,
) -> dict:
    story = await _published_story(db, slug)

    parent: Comment | None = None
    if parent_id is not None:
        parent = await db.get(Comment, parent_id)
        if parent is None or parent.story_id != story.id:
            raise HTTPException(status_code=404, detail="комментарий не найден")
        if parent.parent_id is not None:
            # только один уровень вложенности
            raise HTTPException(
                status_code=400, detail="можно ответить только на комментарий первого уровня"
            )
        if parent.is_deleted:
            raise HTTPException(status_code=400, detail="нельзя ответить на удалённый комментарий")

    comment = Comment(
        story_id=story.id,
        user_id=user_id,
        parent_id=parent_id,
        text=text.strip(),
        photo_url=photo_url,
    )
    if not comment.text and not photo_url:
        raise HTTPException(status_code=400, detail="комментарий пустой")
    db.add(comment)
    # достаём серверные значения (created_at) до коммита эндпоинта
    await db.flush()
    await db.refresh(comment)

    # авторке родительского комментария приятно знать об ответе
    if parent is not None and parent.user_id != user_id:
        profile = await db.get(UserProfile, user_id)
        await notifications_service.create(
            db,
            parent.user_id,
            notifications_service.KIND_COMMENT_REPLY,
            {
                "actor_name": (profile.display_name if profile else None) or "пользовательница",
                "actor_id": str(user_id),
                "slug": slug,
                "title": story.title,
            },
        )

    profile = await db.get(UserProfile, user_id)
    return {
        "id": str(comment.id),
        "story_id": str(comment.story_id),
        "parent_id": str(comment.parent_id) if comment.parent_id else None,
        "user_id": str(comment.user_id),
        "display_name": (profile.display_name if profile else None) or "пользовательница",
        "text": comment.text,
        "photo_url": comment.photo_url,
        "is_deleted": False,
        "created_at": comment.created_at,
    }


async def delete_comment(db: AsyncSession, user_id: UUID, comment_id: UUID, is_staff: bool) -> None:
    # мягкое удаление: текст очищается, ответы остаются с контекстом
    comment = await db.get(Comment, comment_id)
    if comment is None:
        raise HTTPException(status_code=404, detail="комментарий не найден")
    if comment.user_id != user_id and not is_staff:
        raise HTTPException(status_code=403, detail="удалять можно только свои комментарии")
    comment.is_deleted = True
    comment.text = ""
    # файл фото убираем с диска: комментария больше нет
    if comment.photo_url:
        photos_service.delete_photo_file(comment.photo_url)
        comment.photo_url = None
