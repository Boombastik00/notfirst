from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models import User
from app.rate_limit import limiter
from app.schemas.discovery import (
    DailyOut,
    ModerationRejectIn,
    ModerationUpdateIn,
    PendingStoryOut,
    RecommendationOut,
    StoryCardFull,
    SubmitOfficialIn,
    SubmitStoryIn,
)
from app.services import discovery as discovery_service

router = APIRouter(tags=["discovery"])


def _staff_dep():
    from app.api.deps import require_role
    from app.models.enums import UserRole

    return require_role(UserRole.ADMIN, UserRole.EDITOR, UserRole.MODERATOR)


@router.get("/stories/daily", response_model=DailyOut)
async def story_of_the_day(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DailyOut:
    story = await discovery_service.story_of_the_day(db)
    if story is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="историй пока нет")
    return DailyOut(story=StoryCardFull(**story))


@router.get("/stories/random", response_model=RecommendationOut)
async def random_story(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RecommendationOut:
    # случайная по известному из профиля, иначе совсем случайная
    from app.models import UserProfile

    profile = await db.get(UserProfile, user.id)
    story = await discovery_service.random_story(
        db,
        age_tag_id=profile.age_tag_id if profile else None,
        country_tag_id=profile.country_tag_id if profile else None,
    )
    return RecommendationOut(story=StoryCardFull(**story) if story else None, random=True)


@router.get("/recommendations", response_model=RecommendationOut)
@limiter.limit("30/minute")
async def recommend(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    profession: Annotated[int | None, Query(description="тег профессии из ответа")] = None,
    field: Annotated[int | None, Query(description="тег сферы из ответа")] = None,
    obstacle: Annotated[
        list[int] | None, Query(description="теги сомнений, можно несколько")
    ] = None,
    community_only: bool = False,
) -> RecommendationOut:
    result = await discovery_service.recommend(
        db,
        profession_tag_id=profession,
        field_tag_id=field,
        obstacle_tag_ids=obstacle,
        community_only=community_only,
        user_id=user.id,
    )
    if result is None:
        return RecommendationOut()
    from app.schemas.discovery import FeedItem, MatchReason

    return RecommendationOut(
        feed=[
            FeedItem(
                story=StoryCardFull(**item["story"]),
                match_reasons=[MatchReason(**r) for r in item["match_reasons"]],
                random=item["random"],
            )
            for item in result["feed"]
        ],
    )


@router.post("/stories/submit", status_code=202)
@limiter.limit("5/hour")
async def submit_story(
    request: Request,
    payload: SubmitStoryIn,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    from app.services import submissions as submissions_service

    story = await submissions_service.submit_story(
        db,
        user,
        text=payload.text,
        title=payload.title,
        field_tag_ids=payload.field_tag_ids,
        profession_tag_ids=payload.profession_tag_ids,
        obstacle_tag_ids=payload.obstacle_tag_ids,
        consent_publication=payload.consent_publication,
    )
    await db.commit()
    return {"detail": "спасибо, история отправлена на модерацию", "slug": story.slug}


def _author_dep():
    from app.api.deps import require_role
    from app.models.enums import UserRole

    # официальные истории пишут авторки и выше
    return require_role(UserRole.ADMIN, UserRole.EDITOR)


@router.post("/stories/official", status_code=202)
@limiter.limit("10/hour")
async def submit_official(
    request: Request,
    payload: SubmitOfficialIn,
    user: Annotated[User, Depends(_author_dep())],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    from app.services import official_stories as official_service

    story = await official_service.submit_official(
        db,
        user,
        title=payload.title,
        text=payload.text,
        sources=[s.model_dump() for s in payload.sources],
        field_tag_ids=payload.field_tag_ids,
        profession_tag_ids=payload.profession_tag_ids,
        obstacle_tag_ids=payload.obstacle_tag_ids,
        country_tag_id=payload.country_tag_id,
        age_tag_id=payload.age_tag_id,
        story_request_id=payload.story_request_id,
    )
    await db.commit()
    return {"detail": "спасибо, официальная история отправлена на модерацию", "slug": story.slug}


@router.get("/moderation/pending", response_model=list[PendingStoryOut])
async def get_pending(
    user: Annotated[User, Depends(_staff_dep())],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[PendingStoryOut]:
    from app.services import submissions as submissions_service

    return [PendingStoryOut(**s) for s in await submissions_service.pending_stories(db)]


def _editor_dep():
    from app.api.deps import require_role
    from app.models.enums import UserRole

    # редактирование текста историй — редакторкам и выше
    return require_role(UserRole.ADMIN, UserRole.EDITOR)


@router.get("/editing/pending", response_model=list[PendingStoryOut])
async def get_editing(
    user: Annotated[User, Depends(_editor_dep())],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[PendingStoryOut]:
    from app.services import submissions as submissions_service

    return [PendingStoryOut(**s) for s in await submissions_service.editing_stories(db)]


class EditorSaveIn(BaseModel):
    text: str = Field(min_length=200, max_length=50000)
    note: str | None = Field(default=None, max_length=1000)


@router.put("/editing/{story_id}/text", status_code=204)
async def editor_save(
    story_id: str,
    payload: EditorSaveIn,
    user: Annotated[User, Depends(_editor_dep())],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    from app.services import submissions as submissions_service

    story = await submissions_service.get_editing_story(db, story_id)
    if story is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="история в редактуре не найдена")
    await submissions_service.editor_save_text(
        db, story, editor=user, text=payload.text, note=payload.note
    )
    await db.commit()
    from fastapi import Response

    return Response(status_code=204)


@router.post("/editing/{story_id}/send", status_code=204)
async def editor_send(
    story_id: str,
    user: Annotated[User, Depends(_editor_dep())],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    # правки готовы: история уходит модераторше
    from fastapi import HTTPException, Response

    from app.services import submissions as submissions_service

    story = await submissions_service.get_editing_story(db, story_id)
    if story is None:
        raise HTTPException(status_code=404, detail="история в редактуре не найдена")
    if story.edited_by is None:
        raise HTTPException(status_code=400, detail="сначала сохраните правки текста")
    await submissions_service.editor_send_to_moderation(db, story)
    await db.commit()
    return Response(status_code=204)


@router.post("/moderation/{story_id}/publish", status_code=204)
async def publish(
    story_id: str,
    user: Annotated[User, Depends(_staff_dep())],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: ModerationUpdateIn | None = None,
):
    from app.services import submissions as submissions_service

    # если модераторша принесла поправки тегов — применяем до публикации
    if payload is not None:
        await submissions_service.moderate_story_tags(
            db,
            story_id,
            field_tag_ids=payload.field_tag_ids,
            profession_tag_ids=payload.profession_tag_ids,
            obstacle_tag_ids=payload.obstacle_tag_ids,
            country_tag_id=payload.country_tag_id,
            age_tag_id=payload.age_tag_id,
        )
    if not await submissions_service.publish_story(db, story_id):
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="история не найдена или уже обработана")
    await db.commit()
    return Response(status_code=204)


@router.post("/moderation/{story_id}/reject", status_code=204)
async def reject(
    story_id: str,
    user: Annotated[User, Depends(_staff_dep())],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: ModerationRejectIn,
):
    from app.services import submissions as submissions_service

    # причина отказа обязательна: она уйдёт писательнице в уведомлении
    if not await submissions_service.reject_story(db, story_id, reason=payload.reason):
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="история не найдена или уже обработана")
    await db.commit()
    return Response(status_code=204)
