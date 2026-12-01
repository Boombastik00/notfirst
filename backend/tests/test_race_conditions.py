import asyncio

import pytest
from sqlalchemy import select

from app.models import Favorite, Notification, Story, Subscription

pytestmark = pytest.mark.asyncio


async def _login(api_client, fake_google, sub, email):
    fake_google(sub=sub, email=email)
    resp = await api_client.get("/api/v1/auth/google/callback")
    assert resp.status_code == 302


async def _user_id(db_session, sub):
    from app.models import AuthIdentity

    return (
        await db_session.execute(
            select(AuthIdentity.user_id).where(AuthIdentity.provider_sub == sub)
        )
    ).scalar_one()


async def test_concurrent_subscribe_is_idempotent(api_client, db_session, fake_google):
    # гонка двух подписок на одну пару не должна ронять сервер 500-м
    await _login(api_client, fake_google, "sub-race-1", "race1@example.com")  # авторка
    author_id = str(await _user_id(db_session, "sub-race-1"))
    await _login(api_client, fake_google, "sub-race-2", "race2@example.com")

    async def put():
        return await api_client.put(f"/api/v1/subscriptions/{author_id}")

    results = await asyncio.gather(put(), put(), put())
    codes = {r.status_code for r in results}
    assert codes == {204}, f"ожидали только 204, получили {codes}"

    # ровно одна строка в базе
    user = await _user_id(db_session, "sub-race-2")
    rows = (
        await db_session.execute(
            select(Subscription).where(
                Subscription.user_id == user, Subscription.author_id == author_id
            )
        )
    ).scalars().all()
    assert len(rows) == 1

    # уборка
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == author_id)
    )
    await db_session.execute(
        Subscription.__table__.delete().where(Subscription.user_id == user)
    )
    await db_session.commit()


async def test_concurrent_favorite_is_idempotent(api_client, db_session, fake_google):
    # гонка двух сохранений одной истории не должна ронять сервер
    await _login(api_client, fake_google, "sub-race-3", "race3@example.com")

    async def put():
        return await api_client.put("/api/v1/favorites/demo-maria-curie")

    results = await asyncio.gather(put(), put(), put())
    codes = {r.status_code for r in results}
    assert codes == {204}, f"ожидали только 204, получили {codes}"

    user = await _user_id(db_session, "sub-race-3")
    story_id = (
        await db_session.execute(select(Story.id).where(Story.slug == "demo-maria-curie"))
    ).scalar_one()
    rows = (
        await db_session.execute(
            select(Favorite).where(Favorite.user_id == user, Favorite.story_id == story_id)
        )
    ).scalars().all()
    assert len(rows) == 1

    # уборка
    await db_session.execute(
        Notification.__table__.delete().where(
            Notification.payload["slug"].astext == "demo-maria-curie"
        )
    )
    await db_session.execute(Favorite.__table__.delete().where(Favorite.user_id == user))
    await db_session.commit()


async def test_read_notification_of_other_returns_404(api_client, db_session, fake_google):
    # чужое уведомление не должно отвечаться тихим 204 — это оракул перебора id
    await _login(api_client, fake_google, "sub-race-4", "race4@example.com")
    resp = await api_client.post("/api/v1/notifications/999999/read")
    assert resp.status_code == 404
