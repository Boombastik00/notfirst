from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Story, StoryTag, Tag, TagGroup, User, UserProfile
from app.models.enums import (
    PublicationStatus,
    StoryType,
    VerificationStatus,
)

# пользовательская история: пока это черновик на модерации
SUBMIT_STATUS = (VerificationStatus.PENDING, PublicationStatus.DRAFT)


# тег должен принадлежать своей группе, иначе сабмит не принимает
async def _checked(db: AsyncSession, tag_id: int | None, group: str) -> int | None:
    if tag_id is None:
        return None
    row = (
        await db.execute(
            select(Tag.id)
            .join(TagGroup, TagGroup.id == Tag.group_id)
            .where(Tag.id == tag_id, TagGroup.code == group)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=400, detail=f"тег не из группы {group}")
    return row


async def _checked_list(db: AsyncSession, ids: list[int] | None, group: str) -> list[int]:
    # каждый тег из списка должен принадлежать своей группе
    if not ids:
        return []
    unique = list(dict.fromkeys(ids))
    rows = (
        await db.execute(
            select(Tag.id)
            .join(TagGroup, TagGroup.id == Tag.group_id)
            .where(Tag.id.in_(unique), TagGroup.code == group)
        )
    ).scalars().all()
    if len(rows) != len(unique):
        raise HTTPException(status_code=400, detail=f"один из тегов не из группы {group}")
    return unique


async def submit_story(
    db: AsyncSession,
    user: User,
    *,
    text: str,
    title: str | None = None,
    field_tag_ids: list[int] | None = None,
    profession_tag_ids: list[int] | None = None,
    obstacle_tag_ids: list[int] | None = None,
    consent_publication: bool = False,
    photo_urls: list[str] | None = None,
) -> Story:
    text = text.strip()
    if not consent_publication:
        raise HTTPException(
            status_code=400,
            detail="для публикации нужно согласие на распространение сведений из истории",
        )
    if len(text) < 50:
        raise HTTPException(status_code=400, detail="расскажите чуть подробнее, хотя бы пару предложений")
    if len(text) > 15000:
        raise HTTPException(status_code=400, detail="история получилась слишком длинной")

    field_tag_ids = await _checked_list(db, field_tag_ids, "fields")
    profession_tag_ids = await _checked_list(db, profession_tag_ids, "professions")
    obstacle_tag_ids = await _checked_list(db, obstacle_tag_ids, "obstacles")

    # страну и возрастную категорию героини берём из профиля авторки:
    # она сама рассказала о себе, подборка читательниц станет точнее
    profile = await db.get(UserProfile, user.id)
    country_tag_id = profile.country_tag_id if profile else None
    age_tag_id = profile.age_tag_id if profile else None

    story = Story(
        slug=await _unique_slug(db),
        title=title.strip() if title and title.strip() else "история без названия",
        woman_name=await _display_name(db, user),
        short_description=text[:200].rsplit(" ", 1)[0] + "…",
        full_text=text,
        story_type=StoryType.COMMUNITY_STORY,
        verification_status=SUBMIT_STATUS[0],
        publication_status=SUBMIT_STATUS[1],
        country_tag_id=country_tag_id,
        age_tag_id=age_tag_id,
        is_anonymous=False,
        created_by=user.id,
    )
    db.add(story)
    await db.flush()

    # сферы, профессии и сомнения — обычные m2m-теги, можно несколько
    for tag_id in [*field_tag_ids, *profession_tag_ids, *obstacle_tag_ids]:
        db.add(StoryTag(story_id=story.id, tag_id=tag_id))

    from app.services import consents as consents_service

    await consents_service.record(
        db, user.id, consents_service.KIND_PUBLICATION, note=f"story:{story.slug}"
    )

    # фотографии истории: до трёх, показываются после текста
    if photo_urls:
        from app.services import story_photos as story_photos_service

        await story_photos_service.add_story_photos(db, story.id, photo_urls)
    return story


async def _display_name(db: AsyncSession, user: User) -> str:
    # имя героини истории: только имя из профиля, без email
    profile = await db.get(UserProfile, user.id)
    return (profile.display_name if profile else None) or "пользовательница"


async def _unique_slug(db: AsyncSession) -> str:
    import uuid as _uuid

    return f"story-{_uuid.uuid4().hex[:12]}"


async def pending_stories(db: AsyncSession) -> list[dict]:
    # очередь модераторши: только дошедшее до неё, без редактируемых
    stories = (
        (
            await db.execute(
                select(Story)
                .where(
                    Story.verification_status == VerificationStatus.PENDING,
                    Story.publication_status != PublicationStatus.EDITING,
                )
                .order_by(Story.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    # источники одним запросом: у официальных сабмитов они приходят сразу
    from app.models import StorySource

    source_rows = (
        await db.execute(
            select(StorySource.story_id, StorySource.title, StorySource.url).where(
                StorySource.story_id.in_([s.id for s in stories])
            )
        )
    ).all()
    sources_by_story: dict = {}
    for story_id, title, url in source_rows:
        sources_by_story.setdefault(story_id, []).append({"title": title, "url": url})

    # m2m-теги исторей: разложить по группам чтобы модераторша видела выбор авторки
    tag_rows = (
        await db.execute(
            select(StoryTag.story_id, StoryTag.tag_id, TagGroup.code)
            .join(Tag, Tag.id == StoryTag.tag_id)
            .join(TagGroup, TagGroup.id == Tag.group_id)
            .where(
                StoryTag.story_id.in_([s.id for s in stories]),
                TagGroup.code.in_(["fields", "obstacles", "professions"]),
            )
        )
    ).all()
    tags_by_story: dict = {}
    for story_id, tag_id, group in tag_rows:
        tags_by_story.setdefault(story_id, {"fields": [], "obstacles": [], "professions": []})[
            group
        ].append(tag_id)

    return [
        {
            "id": str(s.id),
            "slug": s.slug,
            "title": s.title,
            "text": s.full_text,
            "created_by": str(s.created_by) if s.created_by else None,
            "created_at": s.created_at,
            "story_type": s.story_type.value,
            "sources": sources_by_story.get(s.id, []),
            "field_tag_ids": tags_by_story.get(s.id, {}).get("fields", []),
            "profession_tag_ids": tags_by_story.get(s.id, {}).get("professions", []),
            "obstacle_tag_ids": tags_by_story.get(s.id, {}).get("obstacles", []),
            "country_tag_id": s.country_tag_id,
            "age_tag_id": s.age_tag_id,
            # правки редакторки: заметка для модераторши и подпись
            "editor_note": s.editor_note,
            "edited_by": str(s.edited_by) if s.edited_by else None,
        }
        for s in stories
    ]


async def publish_story(db: AsyncSession, story_id: str) -> bool:
    from datetime import UTC, datetime

    story = await _get_submission(db, story_id)
    if story is None:
        return False
    story.verification_status = VerificationStatus.VERIFIED
    story.publication_status = PublicationStatus.PUBLISHED
    story.published_at = datetime.now(UTC)
    db.add(story)

    from app.services import notifications as notifications_service

    if story.created_by is not None:
        # радостная новость авторке
        await notifications_service.create(
            db,
            story.created_by,
            notifications_service.KIND_STORY_PUBLISHED,
            {"slug": story.slug, "title": story.title},
        )

        # и её подписчицам: новая история от той кого они читают
        from app.models import Subscription

        subscriber_rows = (
            await db.execute(
                select(Subscription.user_id).where(Subscription.author_id == story.created_by)
            )
        ).scalars().all()
        for subscriber_id in subscriber_rows:
            await notifications_service.create(
                db,
                subscriber_id,
                notifications_service.KIND_NEW_FROM_SUBSCRIPTION,
                {"slug": story.slug, "title": story.title},
            )

    # если история написана по заявке — авторка идеи тоже радуется
    from app.models import StoryRequest

    request = (
        await db.execute(select(StoryRequest).where(StoryRequest.story_id == story.id))
    ).scalar_one_or_none()
    if request is not None and request.created_by != story.created_by:
        from app.models import UserProfile

        author_profile = await db.get(UserProfile, story.created_by) if story.created_by else None
        await notifications_service.create(
            db,
            request.created_by,
            notifications_service.KIND_IDEA_PUBLISHED,
            {
                "slug": story.slug,
                "title": story.title,
                "actor_name": (author_profile.display_name if author_profile else None)
                or "писательница",
            },
        )
    return True


async def moderate_story_tags(
    db: AsyncSession,
    story_id: str,
    *,
    field_tag_ids: list[int] | None,
    profession_tag_ids: list[int] | None,
    obstacle_tag_ids: list[int] | None,
    country_tag_id: int | None = None,
    age_tag_id: int | None = None,
) -> bool:
    # модераторша правит теги перед публикацией: страна и возраст в колонках,
    # сферы, профессии и сомнения в m2m, чужие темы не трогаем
    story = await _get_submission(db, story_id)
    if story is None:
        return False

    story.country_tag_id = country_tag_id
    story.age_tag_id = age_tag_id
    db.add(story)

    field_tag_ids = await _checked_list(db, field_tag_ids, "fields")
    profession_tag_ids = await _checked_list(db, profession_tag_ids, "professions")
    obstacle_tag_ids = await _checked_list(db, obstacle_tag_ids, "obstacles")

    # прежние сферы, профессии и сомнения убираем, темы остаются как были
    await db.execute(
        delete(StoryTag).where(
            StoryTag.story_id == story.id,
            StoryTag.tag_id.in_(
                select(Tag.id).where(
                    Tag.group_id.in_(
                        select(TagGroup.id).where(
                            TagGroup.code.in_(["fields", "obstacles", "professions"])
                        )
                    )
                )
            ),
        )
    )
    for tag_id in [*field_tag_ids, *profession_tag_ids, *obstacle_tag_ids]:
        db.add(StoryTag(story_id=story.id, tag_id=tag_id))
    await db.flush()
    return True


async def reject_story(db: AsyncSession, story_id: str, reason: str = "") -> bool:
    from app.services import notifications as notifications_service

    story = await _get_submission(db, story_id)
    if story is None:
        return False
    author_id = story.created_by
    title = story.title
    await db.delete(story)
    await db.flush()
    if author_id:
        # причина отказа объясняет писательнице что не так
        await notifications_service.create(
            db,
            author_id,
            notifications_service.KIND_STORY_REJECTED,
            {"title": title, "reason": reason.strip() or "не прошла модерацию"},
        )
        author = await db.get(User, author_id)
        if author is not None:
            author.has_rejection_notice = True
            db.add(author)
    return True


async def _get_submission(db: AsyncSession, story_id: str):
    from uuid import UUID

    try:
        parsed = UUID(story_id)
    except ValueError:
        return None
    story = await db.get(Story, parsed)
    if (
        story is None
        or story.verification_status != VerificationStatus.PENDING
        or story.publication_status == PublicationStatus.EDITING
    ):
        return None
    return story


async def editing_stories(db: AsyncSession) -> list[dict]:
    # очередь редакторки: черновики со статусом editing
    stories = (
        (
            await db.execute(
                select(Story)
                .where(Story.publication_status == PublicationStatus.EDITING)
                .order_by(Story.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    # источники одним запросом: у официальных сабмитов они приходят сразу
    from app.models import StorySource

    source_rows = (
        await db.execute(
            select(StorySource.story_id, StorySource.title, StorySource.url).where(
                StorySource.story_id.in_([s.id for s in stories])
            )
        )
    ).all()
    sources_by_story: dict = {}
    for story_id, title, url in source_rows:
        sources_by_story.setdefault(story_id, []).append({"title": title, "url": url})

    return [
        {
            "id": str(s.id),
            "slug": s.slug,
            "title": s.title,
            "text": s.full_text,
            "created_by": str(s.created_by) if s.created_by else None,
            "created_at": s.created_at,
            "story_type": s.story_type.value,
            "sources": sources_by_story.get(s.id, []),
            "field_tag_ids": [],
            "profession_tag_ids": [],
            "obstacle_tag_ids": [],
            "country_tag_id": s.country_tag_id,
            "age_tag_id": s.age_tag_id,
            "editor_note": s.editor_note,
            "edited_by": str(s.edited_by) if s.edited_by else None,
        }
        for s in stories
    ]


async def get_editing_story(db: AsyncSession, story_id) -> Story | None:
    # история в редактуре: редакторка берёт любой черновик editing
    from uuid import UUID

    try:
        parsed = UUID(str(story_id))
    except ValueError:
        return None
    story = await db.get(Story, parsed)
    if story is None or story.publication_status != PublicationStatus.EDITING:
        return None
    return story


async def editor_save_text(
    db: AsyncSession,
    story: Story,
    *,
    editor: User,
    text: str,
    note: str | None,
) -> None:
    # редакторка правит только текст: категории и заголовок не её поля
    text = (text or "").strip()
    if len(text) < 200:
        raise HTTPException(status_code=400, detail="история слишком короткая после правки")
    if len(text) > 50000:
        raise HTTPException(status_code=400, detail="история слишком длинная")

    note = (note or "").strip()
    if len(note) > 1000:
        raise HTTPException(status_code=400, detail="заметка слишком длинная")

    story.full_text = text
    story.short_description = text[:200].rsplit(" ", 1)[0] + "…"
    story.edited_by = editor.id
    story.editor_note = note or None
    db.add(story)


async def editor_send_to_moderation(db: AsyncSession, story: Story) -> None:
    # после правок — модераторше
    story.publication_status = PublicationStatus.DRAFT
    story.verification_status = VerificationStatus.PENDING
    db.add(story)


async def acknowledge_rejection(db: AsyncSession, user: User) -> None:
    user.has_rejection_notice = False
    db.add(user)
