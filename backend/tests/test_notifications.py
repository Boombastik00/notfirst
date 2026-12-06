import pytest
from sqlalchemy import select

from app.models import PushSubscription, Story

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


async def test_community_story_inherits_profile_country_age(api_client, db_session, fake_google):
    # страна и возрастная категория пользовательской истории приходят из профиля
    from app.models import Tag, TagGroup

    await _login(api_client, fake_google, "sub-ntf-7", "ntf7@example.com")

    country_id = (
        await db_session.execute(
            select(Tag.id).join(TagGroup).where(TagGroup.code == "countries").limit(1)
        )
    ).scalar_one()
    age_id = (
        await db_session.execute(
            select(Tag.id).join(TagGroup).where(TagGroup.code == "age_categories").limit(1)
        )
    ).scalar_one()
    assert (
        await api_client.patch(
            "/api/v1/profile",
            json={"country_tag_id": country_id, "age_tag_id": age_id},
        )
    ).status_code == 200

    slug = await _submit_story(api_client)
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    assert story.country_tag_id == country_id
    assert story.age_tag_id == age_id

    await db_session.delete(story)
    await db_session.commit()


async def test_notifications_require_auth(api_client):
    resp = await api_client.get("/api/v1/notifications")
    assert resp.status_code == 401
    resp = await api_client.post("/api/v1/notifications/read-all")
    assert resp.status_code == 401
    resp = await api_client.delete("/api/v1/notifications")
    assert resp.status_code == 401


async def test_clear_all_wipes_journal(api_client, db_session, fake_google):
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-ntf-6", "ntf6@example.com")
    await _set_role(db_session, "sub-ntf-6", UserRole.MODERATOR)

    # накапливаем пару событий
    slug = await _submit_story(api_client)
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    assert (await api_client.post(f"/api/v1/moderation/{story.id!s}/publish")).status_code == 204
    slug2 = await _submit_story(api_client)
    story2 = (await db_session.execute(select(Story).where(Story.slug == slug2))).scalar_one()
    assert (
        await api_client.post(
            f"/api/v1/moderation/{story2.id!s}/reject",
            json={"reason": "не хватает подробностей"},
        )
    ).status_code == 204

    data = (await api_client.get("/api/v1/notifications")).json()
    assert len(data["items"]) == 2

    # очистка до нуля, счётчик тоже пуст
    assert (await api_client.delete("/api/v1/notifications")).status_code == 204
    data = (await api_client.get("/api/v1/notifications")).json()
    assert data["items"] == []
    assert data["unread"] == 0
    me = (await api_client.get("/api/v1/auth/me")).json()
    assert me["unread_count"] == 0

    # уборка
    await db_session.delete(story)
    await db_session.commit()


async def test_publish_and_reject_create_notifications(api_client, db_session, fake_google):
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-ntf-1", "ntf1@example.com")  # авторка
    await _set_role(db_session, "sub-ntf-1", UserRole.MODERATOR)

    slug = await _submit_story(api_client)
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    story_id = str(story.id)

    # публикация радует авторку
    resp = await api_client.post(f"/api/v1/moderation/{story_id}/publish")
    assert resp.status_code == 204
    data = (await api_client.get("/api/v1/notifications")).json()
    assert data["unread"] == 1
    item = data["items"][-1]
    assert item["kind"] == "story_published"
    assert item["payload"]["slug"] == slug
    assert item["read_at"] is None

    # в профиле счётчик тоже виден
    me = (await api_client.get("/api/v1/auth/me")).json()
    assert me["unread_count"] == 1

    # отмечаем прочитанным
    resp = await api_client.post(f"/api/v1/notifications/{item['id']}/read")
    assert resp.status_code == 204
    data = (await api_client.get("/api/v1/notifications")).json()
    assert data["unread"] == 0
    assert data["items"][-1]["read_at"] is not None

    # отклонение создаёт второе событие с причиной для писательницы
    slug2 = await _submit_story(api_client)
    story2 = (await db_session.execute(select(Story).where(Story.slug == slug2))).scalar_one()
    resp = await api_client.post(
        f"/api/v1/moderation/{story2.id!s}/reject",
        json={"reason": "история слишком короткая"},
    )
    assert resp.status_code == 204
    data = (await api_client.get("/api/v1/notifications")).json()
    assert data["unread"] == 1
    assert data["items"][-1]["kind"] == "story_rejected"
    assert data["items"][-1]["payload"]["reason"] == "история слишком короткая"

    # причина обязательна: пустое тело даёт 422
    slug3 = await _submit_story(api_client)
    story3 = (await db_session.execute(select(Story).where(Story.slug == slug3))).scalar_one()
    resp = await api_client.post(f"/api/v1/moderation/{story3.id!s}/reject")
    assert resp.status_code == 422

    # прочитать все разом
    resp = await api_client.post("/api/v1/notifications/read-all")
    assert resp.status_code == 204
    data = (await api_client.get("/api/v1/notifications")).json()
    assert data["unread"] == 0

    # уборка
    for s in (story, story2):
        await db_session.delete(s)
    await db_session.commit()


async def test_badge_grant_creates_notification(api_client, db_session, fake_google):
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-ntf-2", "ntf2@example.com")
    target_id = await _user_id(db_session, "sub-ntf-2")

    await _login(api_client, fake_google, "sub-ntf-3", "ntf3@example.com")  # модераторша
    await _set_role(db_session, "sub-ntf-3", UserRole.MODERATOR)

    resp = await api_client.post(f"/api/v1/u/{target_id}/badges", json={"badge": "author"})
    assert resp.status_code == 204

    # событие лежит у владелицы бейджа
    await db_session.commit()

    await _login(api_client, fake_google, "sub-ntf-2", "ntf2@example.com")
    data = (await api_client.get("/api/v1/notifications")).json()
    kinds = [i["kind"] for i in data["items"]]
    assert "badge_granted" in kinds
    item = next(i for i in data["items"] if i["kind"] == "badge_granted")
    assert item["payload"]["label"] == "авторка"


async def test_favorite_creates_notification_once(api_client, db_session, fake_google):
    # авторка пишет и сама себя публикует через роль модераторши
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-ntf-4", "ntf4@example.com")
    author_id = await _user_id(db_session, "sub-ntf-4")
    await _set_role(db_session, "sub-ntf-4", UserRole.MODERATOR)

    slug = await _submit_story(api_client)
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    assert (await api_client.post(f"/api/v1/moderation/{story.id!s}/publish")).status_code == 204

    # читательница сохраняет историю
    await _login(api_client, fake_google, "sub-ntf-5", "ntf5@example.com")
    assert (await api_client.put(f"/api/v1/favorites/{slug}")).status_code == 204

    await _login(api_client, fake_google, "sub-ntf-4", "ntf4@example.com")
    data = (await api_client.get("/api/v1/notifications")).json()
    fav = [i for i in data["items"] if i["kind"] == "story_favorited"]
    assert len(fav) == 1
    assert fav[0]["payload"]["slug"] == slug
    assert fav[0]["payload"]["actor_name"] == "Тестовая Пользовательница"

    # повторное сохранение не дублирует событие
    await _login(api_client, fake_google, "sub-ntf-5", "ntf5@example.com")
    assert (await api_client.put(f"/api/v1/favorites/{slug}")).status_code == 204
    await _login(api_client, fake_google, "sub-ntf-4", "ntf4@example.com")
    data = (await api_client.get("/api/v1/notifications")).json()
    fav = [i for i in data["items"] if i["kind"] == "story_favorited"]
    assert len(fav) == 1

    # чужие уведомления не читаются и не отдаются
    await _login(api_client, fake_google, "sub-ntf-5", "ntf5@example.com")
    data = (await api_client.get("/api/v1/notifications")).json()
    assert data["items"] == []
    assert data["unread"] == 0

    # уборка
    from app.models import Notification

    await db_session.delete(story)
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == author_id)
    )
    await db_session.commit()


async def test_push_subscriptions_crud(api_client, db_session, fake_google):
    """браузер подписывается на шторки, отписывается, чужие подписки не трогает"""
    await _login(api_client, fake_google, "sub-push-1", "push1@example.com")
    me = (await api_client.get("/api/v1/auth/me")).json()
    uid = me["id"]

    # публичный ключ отдаётся без сессии
    key_resp = await api_client.get("/api/v1/notifications/push/key")
    assert key_resp.status_code == 200
    assert "public_key" in key_resp.json()

    sub_body = {
        "endpoint": "https://push.example.com/sub/1",
        "keys": {"p256dh": "abc", "auth": "def"},
    }
    resp = await api_client.post("/api/v1/notifications/push/subscribe", json=sub_body)
    assert resp.status_code == 204

    # повторная подписка тем же endpoint не плодит дубликаты
    resp = await api_client.post("/api/v1/notifications/push/subscribe", json=sub_body)
    assert resp.status_code == 204
    rows = list(
        (await db_session.execute(select(PushSubscription).where(PushSubscription.user_id == uid)))
        .scalars()
        .all()
    )
    assert len(rows) == 1
    assert rows[0].endpoint == "https://push.example.com/sub/1"

    # неполная подписка отклоняется
    resp = await api_client.post(
        "/api/v1/notifications/push/subscribe",
        json={"endpoint": "https://push.example.com/sub/2", "keys": {}},
    )
    assert resp.status_code == 400

    # отписка
    resp = await api_client.request(
        "DELETE", "/api/v1/notifications/push/subscribe", json=sub_body
    )
    assert resp.status_code == 204
    db_session.expire_all()
    remaining = (
        await db_session.execute(select(PushSubscription).where(PushSubscription.user_id == uid))
    ).scalars()
    assert remaining.first() is None


async def test_push_subscription_requires_auth(api_client):
    resp = await api_client.post(
        "/api/v1/notifications/push/subscribe",
        json={"endpoint": "https://push.example.com/x", "keys": {"p256dh": "a", "auth": "b"}},
    )
    assert resp.status_code == 401
