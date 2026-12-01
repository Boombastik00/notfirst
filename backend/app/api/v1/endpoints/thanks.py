from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models import User
from app.rate_limit import limiter
from app.schemas.thank import AuthorThanksOut
from app.services import thanks as thanks_service

router = APIRouter(tags=["thanks"])


@router.put("/stories/{slug}/thanks", status_code=204)
@limiter.limit("30/minute")
async def thank_story(
    request: Request,
    slug: Annotated[str, Path(max_length=120)],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    # сказать авторке «спасибо»: без счётчиков и публичных цифр
    await thanks_service.add_thank(db, user.id, slug)
    await db.commit()
    return Response(status_code=204)


@router.get("/thanks", response_model=list[str])
async def my_thanked_slugs(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[str]:
    # что поблагодарила сама пользовательница: начальное состояние кнопки
    return await thanks_service.thanked_slugs(db, user.id)


@router.get("/profile/thanks", response_model=AuthorThanksOut)
async def my_thanks(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthorThanksOut:
    # какие мои истории благодарили — только самой авторке
    data = await thanks_service.author_thanks(db, user.id)
    return AuthorThanksOut(**data)
