"""отправка web push (vapid) подписанным браузерам пользовательниц"""

import asyncio
import json
import logging
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import PushSubscription

logger = logging.getLogger("nf.push")


async def save_subscription(
    db: AsyncSession, user_id: UUID, endpoint: str, p256dh: str, auth: str
) -> None:
    """регистрируем браузер (endpoint уникален: повтор — обновление владельцы)"""
    existing = (
        await db.execute(select(PushSubscription).where(PushSubscription.endpoint == endpoint))
    ).scalar_one_or_none()
    if existing is not None:
        existing.user_id = user_id
        existing.p256dh = p256dh
        existing.auth = auth
        db.add(existing)
        return
    db.add(PushSubscription(user_id=user_id, endpoint=endpoint, p256dh=p256dh, auth=auth))


async def delete_subscription(db: AsyncSession, user_id: UUID, endpoint: str) -> None:
    await db.execute(
        delete(PushSubscription).where(
            PushSubscription.user_id == user_id, PushSubscription.endpoint == endpoint
        )
    )


async def user_subscriptions(db: AsyncSession, user_id: UUID) -> list[PushSubscription]:
    return list(
        (
            await db.execute(
                select(PushSubscription).where(PushSubscription.user_id == user_id)
            )
        ).scalars().all()
    )


def _private_key_pem(raw: str) -> str:
    """ключ может лежать в env как base64 (одной строкой) или как готовый pem"""
    if "BEGIN PRIVATE KEY" in raw:
        return raw
    import base64

    return base64.b64decode(raw).decode()


def _push_one(subscription: PushSubscription, title: str, body: str, url: str) -> bool:
    """синхронная отправка через pywebpush; False = подписка умерла"""
    settings = get_settings()
    if not settings.vapid_private_key or not settings.vapid_public_key:
        return False
    try:
        from pywebpush import webpush

        webpush(
            subscription_info={
                "endpoint": subscription.endpoint,
                "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
            },
            data=json.dumps({"title": title, "body": body, "url": url}, ensure_ascii=False),
            vapid_private_key=_private_key_pem(settings.vapid_private_key),
            vapid_claims={"sub": settings.vapid_subject},
        )
        return True
    except Exception as exc:  # noqa: BLE001 — любые сбои доставки не должны ломать журнал
        logger.info("push не доставлен: %s", exc)
        return False


async def send_to_user(
    db: AsyncSession, user_id: UUID, title: str, body: str, url: str = "/"
) -> None:
    """шлём шторку всем подписанным браузерам пользовательницы (best-effort)"""
    settings = get_settings()
    if not settings.vapid_private_key or not settings.vapid_public_key:
        return  # web push не настроен — это не значит что подписки умерли
    subs = await user_subscriptions(db, user_id)
    if not subs:
        return
    dead: list[str] = []
    for sub in subs:
        ok = await asyncio.to_thread(_push_one, sub, title, body, url)
        if not ok:
            dead.append(sub.endpoint)
    # протухшие подписки чистим чтобы не носить балласт
    if dead:
        await db.execute(delete(PushSubscription).where(PushSubscription.endpoint.in_(dead)))
