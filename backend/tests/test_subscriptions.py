import pytest
from sqlalchemy import select

from app.models import Story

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


async def _submit_story(api_client):
    resp = await api_client.post(
        "/api/v1/stories/submit",
        data={
            "text": "я долго сомневалась стоит ли рассказывать но всё же решилась "
            "потому что мне самой не хватало таких исторей когда я начинала",
            "consent_publication": True,
        },
    )
    assert resp.status_code == 202
    return resp.json()["slug"]


async def test_subscriptions_require_auth(api_client):
    assert (await api_client.get("/api/v1/subscriptions")).status_code == 401
    assert (await api_client.get("/api/v1/subscriptions/feed")).status_code == 401
    assert (await api_client.get("/api/v1/subscriptions/subscribed/00000000-0000-0000-0000-000000000000")).status_code == 401
    resp = await api_client.put(
        "/api/v1/subscriptions/00000000-0000-0000-0000-000000000000"
    )
    assert resp.status_code == 401
    resp = await api_client.delete(
        "/api/v1/subscriptions/00000000-0000-0000-0000-000000000000"
    )
    assert resp.status_code == 401


async def test_subscribe_unsubscribe_cycle(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-sbs-1", "sbs1@example.com")  # авторка
    author_id = str(await _user_id(db_session, "sub-sbs-1"))

    await _login(api_client, fake_google, "sub-sbs-2", "sbs2@example.com")  # подписчица

    resp = await api_client.put(f"/api/v1/subscriptions/{author_id}")
    assert resp.status_code == 204
    # идемпотентность
    assert (await api_client.put(f"/api/v1/subscriptions/{author_id}")).status_code == 204

    # статус для кнопки
    assert (await api_client.get(f"/api/v1/subscriptions/subscribed/{author_id}")).json() is True

    # список подписок
    data = (await api_client.get("/api/v1/subscriptions")).json()
    assert any(a["id"] == author_id for a in data["items"])

    # отписка тоже идемпотентна
    assert (await api_client.delete(f"/api/v1/subscriptions/{author_id}")).status_code == 204
    assert (await api_client.delete(f"/api/v1/subscriptions/{author_id}")).status_code == 204

    assert (await api_client.get(f"/api/v1/subscriptions/subscribed/{author_id}")).json() is False
    data = (await api_client.get("/api/v1/subscriptions")).json()
    assert all(a["id"] != author_id for a in data["items"])


async def test_cannot_subscribe_self_or_unknown(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-sbs-3", "sbs3@example.com")
    me_id = str(await _user_id(db_session, "sub-sbs-3"))

    # на себя
    assert (await api_client.put(f"/api/v1/subscriptions/{me_id}")).status_code == 400

    # несуществующая авторка
    assert (
        await api_client.put("/api/v1/subscriptions/00000000-0000-0000-0000-000000000000")
    ).status_code == 404


async def test_subscribe_notifies_author(api_client, db_session, fake_google):
    from app.models import Notification

    await _login(api_client, fake_google, "sub-sbs-4", "sbs4@example.com")  # авторка
    author_id = str(await _user_id(db_session, "sub-sbs-4"))

    await _login(api_client, fake_google, "sub-sbs-5", "sbs5@example.com")  # подписчица
    subscriber_id = await _user_id(db_session, "sub-sbs-5")
    assert (await api_client.put(f"/api/v1/subscriptions/{author_id}")).status_code == 204

    # авторка видит уведомление о новой подписчице
    await _login(api_client, fake_google, "sub-sbs-4", "sbs4@example.com")
    data = (await api_client.get("/api/v1/notifications")).json()
    matches = [
        i for i in data["items"] if i["kind"] == "new_subscriber"
    ]
    assert len(matches) == 1
    assert matches[0]["payload"]["actor_id"] == str(subscriber_id)

    # уборка
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == author_id)
    )
    from app.models import Subscription

    await db_session.execute(
        Subscription.__table__.delete().where(Subscription.user_id == subscriber_id)
    )
    await db_session.commit()


async def test_publish_notifies_subscriber_and_feed(api_client, db_session, fake_google):
    from app.models import Notification, Subscription
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-sbs-6", "sbs6@example.com")  # авторка
    author_id = await _user_id(db_session, "sub-sbs-6")
    await _set_role(db_session, "sub-sbs-6", UserRole.MODERATOR)

    await _login(api_client, fake_google, "sub-sbs-7", "sbs7@example.com")  # подписчица
    subscriber_id = await _user_id(db_session, "sub-sbs-7")
    assert (await api_client.put(f"/api/v1/subscriptions/{author_id}")).status_code == 204

    # авторка пишет историю и публикует
    await _login(api_client, fake_google, "sub-sbs-6", "sbs6@example.com")
    slug = await _submit_story(api_client)
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    assert (
        await api_client.post(f"/api/v1/moderation/{story.id}/publish")
    ).status_code == 204

    # подписчица получает уведомление
    await _login(api_client, fake_google, "sub-sbs-7", "sbs7@example.com")
    data = (await api_client.get("/api/v1/notifications")).json()
    matches = [
        i for i in data["items"] if i["kind"] == "new_from_subscription"
    ]
    assert len(matches) == 1
    assert matches[0]["payload"]["slug"] == slug
    assert matches[0]["payload"]["title"] == story.title

    # и видит историю в ленте подписок
    feed = (await api_client.get("/api/v1/subscriptions/feed")).json()
    assert any(f["slug"] == slug for f in feed)
    card = next(f for f in feed if f["slug"] == slug)
    assert card["woman_name"] == story.woman_name

    # уборка
    await db_session.delete(story)
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == subscriber_id)
    )
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == author_id)
    )
    await db_session.execute(
        Subscription.__table__.delete().where(Subscription.user_id == subscriber_id)
    )
    await db_session.commit()
