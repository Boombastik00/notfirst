from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models import User
from app.rate_limit import limiter
from app.schemas.subscription import SubscriptionsListOut, SubscriptionStoryOut
from app.services import subscriptions as subscriptions_service

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


@router.put("/{author_id}", status_code=204)
@limiter.limit("60/minute")
async def subscribe(
    request: Request,
    author_id: Annotated[UUID, Path()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await subscriptions_service.subscribe(db, user.id, author_id)
    await db.commit()
    return Response(status_code=204)


@router.delete("/{author_id}", status_code=204)
@limiter.limit("60/minute")
async def unsubscribe(
    request: Request,
    author_id: Annotated[UUID, Path()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await subscriptions_service.unsubscribe(db, user.id, author_id)
    await db.commit()
    return Response(status_code=204)


@router.get("/subscribed/{author_id}", response_model=bool)
async def am_i_subscribed(
    author_id: Annotated[UUID, Path()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> bool:
    # для кнопки на профиле: гость получает false от 401-нормального ответа
    from app.models import Subscription

    existing = (
        await db.execute(
            select(Subscription).where(
                Subscription.user_id == user.id, Subscription.author_id == author_id
            )
        )
    ).scalar_one_or_none()
    return existing is not None


@router.get("", response_model=SubscriptionsListOut)
async def my_subscriptions(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SubscriptionsListOut:
    items = await subscriptions_service.subscriptions_list(db, user.id)
    return SubscriptionsListOut(items=items)


@router.get("/feed", response_model=list[SubscriptionStoryOut])
async def my_feed(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SubscriptionStoryOut]:
    items = await subscriptions_service.subscriptions_feed(db, user.id)
    return [SubscriptionStoryOut(**item) for item in items]
