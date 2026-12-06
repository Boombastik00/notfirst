from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Story, StoryRequest, Tag, TagGroup, UserProfile
from app.services import notifications as notifications_service

# заявки на героинь: пользовательницы предлагают, писательницы пишут


async def _tag_by_group(db: AsyncSession, group_code: str, tag_id: int) -> Tag:
    row = (
        await db.execute(
            select(Tag)
            .join(TagGroup, TagGroup.id == Tag.group_id)
            .where(TagGroup.code == group_code, Tag.id == tag_id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=400, detail=f"тег не из группы {group_code}"
        )
    return row


async def create_request(
    db: AsyncSession,
    user_id: UUID,
    *,
    heroine_name: str,
    profession_tag_id: int | None,
    age_tag_id: int | None,
    country_tag_id: int | None,
    obstacle_tag_id: int | None,
    note: str | None,
) -> dict:
    name = heroine_name.strip()
    if not name or len(name) > 200:
        raise HTTPException(status_code=400, detail="укажите имя героини (до 200 символов)")
    if note and len(note) > 1000:
        raise HTTPException(status_code=400, detail="пояснение слишком длинное")

    # теги проверяем по группам: имя героини само по себе не пд
    if profession_tag_id is not None:
        await _tag_by_group(db, "professions", profession_tag_id)
    if age_tag_id is not None:
        await _tag_by_group(db, "age_categories", age_tag_id)
    if country_tag_id is not None:
        await _tag_by_group(db, "countries", country_tag_id)
    if obstacle_tag_id is not None:
        await _tag_by_group(db, "obstacles", obstacle_tag_id)

    request = StoryRequest(
        created_by=user_id,
        heroine_name=name,
        profession_tag_id=profession_tag_id,
        age_tag_id=age_tag_id,
        country_tag_id=country_tag_id,
        obstacle_tag_id=obstacle_tag_id,
        note=(note or "").strip() or None,
    )
    db.add(request)
    await db.flush()
    return await _request_dict(db, request)


async def _request_dict(db: AsyncSession, request: StoryRequest) -> dict:
    # карточка заявки: названия тегов подтягиваем одним запросом
    tag_ids = {
        request.profession_tag_id,
        request.age_tag_id,
        request.country_tag_id,
        request.obstacle_tag_id,
    }
    tag_ids.discard(None)
    names: dict[int, str] = {}
    if tag_ids:
        rows = (
            await db.execute(select(Tag.id, Tag.name_ru).where(Tag.id.in_(tag_ids)))
        ).all()
        names = dict(rows)

    author_profile = await db.get(UserProfile, request.created_by)
    return {
        "id": str(request.id),
        "heroine_name": request.heroine_name,
        "profession": names.get(request.profession_tag_id),
        "age": names.get(request.age_tag_id),
        "country": names.get(request.country_tag_id),
        "obstacle": names.get(request.obstacle_tag_id),
        "obstacle_tag_id": request.obstacle_tag_id,
        "profession_tag_id": request.profession_tag_id,
        "age_tag_id": request.age_tag_id,
        "country_tag_id": request.country_tag_id,
        "note": request.note,
        "status": request.status,
        "story_id": str(request.story_id) if request.story_id else None,
        "author": {
            "id": str(request.created_by),
            "display_name": (author_profile.display_name if author_profile else None)
            or "пользовательница",
        },
        "created_at": request.created_at,
    }


async def list_open_requests(db: AsyncSession) -> list[dict]:
    # открытые заявки для писательниц
    requests = (
        await db.execute(
            select(StoryRequest)
            .where(StoryRequest.status == "open")
            .order_by(StoryRequest.created_at.desc())
            .limit(100)
        )
    ).scalars().all()
    return [await _request_dict(db, r) for r in requests]


async def my_requests(db: AsyncSession, user_id: UUID) -> list[dict]:
    # заявки пользовательницы: и открытые и написанные
    requests = (
        await db.execute(
            select(StoryRequest)
            .where(StoryRequest.created_by == user_id)
            .order_by(StoryRequest.created_at.desc())
        )
    ).scalars().all()
    result = []
    for r in requests:
        item = await _request_dict(db, r)
        # для написанных — заголовок и слаг истории
        if r.story_id is not None:
            story = await db.get(Story, r.story_id)
            if story is not None:
                item["story"] = {
                    "slug": story.slug,
                    "title": story.title,
                }
        result.append(item)
    return result


async def link_draft(db: AsyncSession, story: Story, request_id: UUID) -> None:
    # при отправке официальной истории по заявке: помечаем заявку занятой
    request = await db.get(StoryRequest, request_id)
    if request is None or request.status != "open":
        raise HTTPException(status_code=400, detail="заявка не найдена или уже занята")
    request.status = "written"
    request.story_id = story.id
    db.add(request)


async def link_story(
    db: AsyncSession, story: Story, request_id: UUID
) -> None:
    # при публикации истории по заявке: связываем и радуем авторку идеи
    request = await db.get(StoryRequest, request_id)
    if request is None:
        return
    request.story_id = story.id
    if request.status != "written":
        request.status = "written"
    db.add(request)

    profile = await db.get(UserProfile, story.created_by) if story.created_by else None
    await notifications_service.create(
        db,
        request.created_by,
        notifications_service.KIND_IDEA_PUBLISHED,
        {
            "slug": story.slug,
            "title": story.title,
            "actor_name": (profile.display_name if profile else None) or "писательница",
        },
    )


async def idea_author_of(db: AsyncSession, story_id) -> dict | None:
    # авторка идеи для подписи на странице истории
    request = (
        await db.execute(
            select(StoryRequest).where(StoryRequest.story_id == story_id)
        )
    ).scalar_one_or_none()
    if request is None:
        return None
    profile = await db.get(UserProfile, request.created_by)
    return {
        "id": str(request.created_by),
        "display_name": (profile.display_name if profile else None) or "пользовательница",
    }
