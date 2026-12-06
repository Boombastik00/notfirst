import pytest
from sqlalchemy import select

from app.models import Notification, Story, StoryThank

pytestmark = pytest.mark.asyncio

SLUG = "demo-ada-lovelace"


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


async def test_thanks_require_auth(api_client):
    resp = await api_client.put(f"/api/v1/stories/{SLUG}/thanks")
    assert resp.status_code == 401
    resp = await api_client.get("/api/v1/profile/thanks")
    assert resp.status_code == 401
    assert (await api_client.get("/api/v1/thanks")).status_code == 401


async def test_thank_idempotent_and_draft_404(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-thx-1", "thx1@example.com")
    story_id = (
        await db_session.execute(select(Story.id).where(Story.slug == SLUG))
    ).scalar_one()

    assert (await api_client.put(f"/api/v1/stories/{SLUG}/thanks")).status_code == 204
    # повтор — не ошибка и не дубль
    assert (await api_client.put(f"/api/v1/stories/{SLUG}/thanks")).status_code == 204
    rows = (
        await db_session.execute(
            select(StoryThank).where(StoryThank.story_id == story_id)
        )
    ).scalars().all()
    assert len(rows) == 1

    # слаги для начального состояния кнопки
    assert (await api_client.get("/api/v1/thanks")).json() == [SLUG]

    # черновик не благодарят
    assert (
        await api_client.put("/api/v1/stories/demo-nina-scientist/thanks")
    ).status_code == 404

    # уборка
    await db_session.execute(StoryThank.__table__.delete().where(StoryThank.story_id == story_id))
    await db_session.commit()


async def test_author_sees_only_own_thanks(api_client, db_session, fake_google):
    # A авторка истории (демо-истории без автора, публикуем свою)
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-thx-2", "thx2@example.com")  # авторка
    author_id = await _user_id(db_session, "sub-thx-2")
    await _set_role(db_session, "sub-thx-2", UserRole.MODERATOR)
    slug = await _submit_story(api_client)
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    assert (
        await api_client.post(f"/api/v1/moderation/{story.id}/publish")
    ).status_code == 204

    # B благодарит
    await _login(api_client, fake_google, "sub-thx-3", "thx3@example.com")
    assert (await api_client.put(f"/api/v1/stories/{slug}/thanks")).status_code == 204

    # авторка видит свою историю с одной благодарностью
    await _login(api_client, fake_google, "sub-thx-2", "thx2@example.com")
    data = (await api_client.get("/api/v1/profile/thanks")).json()
    assert data["thanks_count"] == 1
    card = next(i for i in data["items"] if i["slug"] == slug)
    assert card["thanks"] == 1

    # чужая не видит чужих благодарностей — только свои нули
    await _login(api_client, fake_google, "sub-thx-3", "thx3@example.com")
    data = (await api_client.get("/api/v1/profile/thanks")).json()
    assert all(i["slug"] != slug for i in data["items"])

    # уборка
    await db_session.delete(story)
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == author_id)
    )
    await db_session.commit()


async def test_thank_notifies_author_once(api_client, db_session, fake_google):
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-thx-4", "thx4@example.com")  # авторка
    author_id = await _user_id(db_session, "sub-thx-4")
    await _set_role(db_session, "sub-thx-4", UserRole.MODERATOR)
    slug = await _submit_story(api_client)
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    assert (
        await api_client.post(f"/api/v1/moderation/{story.id}/publish")
    ).status_code == 204

    # поблагодарить дважды — уведомление только одно
    await _login(api_client, fake_google, "sub-thx-5", "thx5@example.com")
    await api_client.put(f"/api/v1/stories/{slug}/thanks")
    await api_client.put(f"/api/v1/stories/{slug}/thanks")

    await _login(api_client, fake_google, "sub-thx-4", "thx4@example.com")
    data = (await api_client.get("/api/v1/notifications")).json()
    matches = [i for i in data["items"] if i["kind"] == "story_thanks"]
    assert len(matches) == 1
    assert matches[0]["payload"]["slug"] == slug

    # уборка
    await db_session.delete(story)
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == author_id)
    )
    await db_session.commit()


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
