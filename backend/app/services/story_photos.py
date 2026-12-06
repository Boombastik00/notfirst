"""фотографии исторей: до трёх, порядок, удаление модераторкой"""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import StoryPhoto

MAX_STORY_PHOTOS = 3


async def add_story_photos(
    db: AsyncSession, story_id: UUID, urls: list[str], *, replace: bool = False
) -> None:
    """прикладывает фото к истории; не больше трёх всего"""
    existing = await story_photo_urls(db, story_id)
    if replace:
        await db.execute(delete(StoryPhoto).where(StoryPhoto.story_id == story_id))
        existing = []
    free = MAX_STORY_PHOTOS - len(existing)
    if len(urls) > free:
        raise HTTPException(
            status_code=400,
            detail=f"к истории можно приложить не больше {MAX_STORY_PHOTOS} фотографий",
        )
    for position, url in enumerate(urls, start=len(existing)):
        db.add(StoryPhoto(story_id=story_id, photo_url=url, position=position))


async def story_photo_urls(db: AsyncSession, story_id: UUID) -> list[str]:
    rows = (
        await db.execute(
            select(StoryPhoto.photo_url)
            .where(StoryPhoto.story_id == story_id)
            .order_by(StoryPhoto.position, StoryPhoto.id)
        )
    ).scalars().all()
    return list(rows)


async def remove_story_photo(db: AsyncSession, story_id: UUID, position: int) -> list[str]:
    """модераторка убирает фото истории по позиции (0..2)"""
    rows = (
        await db.execute(
            select(StoryPhoto)
            .where(StoryPhoto.story_id == story_id)
            .order_by(StoryPhoto.position, StoryPhoto.id)
        )
    ).scalars().all()
    if position < 0 or position >= len(rows):
        raise HTTPException(status_code=404, detail="фотография не найдена")
    victim = rows.pop(position)
    from app.services.photos import delete_photo_file

    delete_photo_file(victim.photo_url)
    await db.execute(delete(StoryPhoto).where(StoryPhoto.id == victim.id))
    # пересчитываем позиции оставшихся
    for new_position, row in enumerate(rows):
        row.position = new_position
        db.add(row)
    return [r.photo_url for r in rows]
