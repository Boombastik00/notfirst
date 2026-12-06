from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.models import User
from app.rate_limit import limiter
from app.schemas.notification import NotificationOut, NotificationsOut
from app.services import notifications as notifications_service
from app.services import push as push_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/push/key")
async def push_public_key() -> dict:
    """публичный vapid-ключ: нужен браузеру для подписки на шторки"""
    return {"public_key": get_settings().vapid_public_key}


class PushSubscriptionIn(BaseModel):
    endpoint: str = Field(max_length=500)
    keys: dict[str, str] = Field(default_factory=dict)


@router.post("/push/subscribe", status_code=204)
@limiter.limit("30/minute")
async def push_subscribe(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    body: PushSubscriptionIn,
) -> Response:
    p256dh = body.keys.get("p256dh", "")
    auth = body.keys.get("auth", "")
    if not p256dh or not auth:
        raise HTTPException(status_code=400, detail="подписка неполная")
    await push_service.save_subscription(db, user.id, body.endpoint, p256dh, auth)
    await db.commit()
    return Response(status_code=204)


@router.delete("/push/subscribe", status_code=204)
@limiter.limit("30/minute")
async def push_unsubscribe(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    body: PushSubscriptionIn,
) -> Response:
    await push_service.delete_subscription(db, user.id, body.endpoint)
    await db.commit()
    return Response(status_code=204)


@router.get("", response_model=NotificationsOut)
async def my_notifications(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationsOut:
    items = await notifications_service.list_notifications(db, user.id)
    unread = await notifications_service.unread_count(db, user.id)
    return NotificationsOut(
        items=[NotificationOut(**item) for item in items],
        unread=unread,
    )


@router.post("/{notification_id}/read", status_code=204)
@limiter.limit("60/minute")
async def read_one(
    request: Request,
    notification_id: Annotated[int, Path()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    # чужое или несуществующее событие ведёт себя как отсутствие
    if not await notifications_service.mark_read(db, user.id, notification_id):
        raise HTTPException(status_code=404, detail="событие не найдено")
    await db.commit()
    return Response(status_code=204)


@router.post("/read-all", status_code=204)
@limiter.limit("60/minute")
async def read_all(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await notifications_service.mark_all_read(db, user.id)
    await db.commit()
    return Response(status_code=204)


@router.delete("", status_code=204)
@limiter.limit("10/minute")
async def clear_all(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    # журнал очищается целиком, новые события придут как обычно
    await notifications_service.delete_all(db, user.id)
    await db.commit()
    return Response(status_code=204)
