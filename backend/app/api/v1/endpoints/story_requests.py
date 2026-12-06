from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_role
from app.core.db import get_db
from app.models import User
from app.models.enums import UserRole
from app.rate_limit import limiter
from app.schemas.story_request import StoryRequestIn, StoryRequestOut
from app.services import story_requests as story_requests_service

router = APIRouter(prefix="/story-requests", tags=["story-requests"])

# писать официальные истории могут авторки (editor) и создательница (admin)
AUTHOR_ROLES = (UserRole.ADMIN, UserRole.EDITOR)


@router.post("", response_model=StoryRequestOut, status_code=201)
@limiter.limit("10/hour")
async def create_story_request(
    request: Request,
    body: StoryRequestIn,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StoryRequestOut:
    # любая вошедшая пользовательница может предложить героиню
    data = await story_requests_service.create_request(
        db,
        user.id,
        heroine_name=body.heroine_name,
        profession_tag_id=body.profession_tag_id,
        age_tag_id=body.age_tag_id,
        country_tag_id=body.country_tag_id,
        obstacle_tag_id=body.obstacle_tag_id,
        note=body.note,
    )
    await db.commit()
    return StoryRequestOut(**data)


@router.get("", response_model=list[StoryRequestOut])
async def open_requests(
    user: Annotated[User, Depends(require_role(*AUTHOR_ROLES))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[StoryRequestOut]:
    # список открытых заявок — только писательницам
    items = await story_requests_service.list_open_requests(db)
    return [StoryRequestOut(**i) for i in items]


@router.get("/mine", response_model=list[StoryRequestOut])
async def my_requests(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[StoryRequestOut]:
    items = await story_requests_service.my_requests(db, user.id)
    return [StoryRequestOut(**i) for i in items]
