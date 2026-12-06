import pytest
from sqlalchemy import select

from app.models import Notification, Story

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


async def _set_role(db_session, sub, role):

    from tests.test_badges import _set_role as set_role

    await set_role(db_session, sub, role)


async def test_story_request_flow(api_client, db_session, fake_google):
    from tests.test_badges import _set_role

    # пользовательница создаёт заявку
    await _login(api_client, fake_google, "sub-req-1", "req1@example.com")
    resp = await api_client.post(
        "/api/v1/story-requests",
        json={"heroine_name": "Ада Лавлейс", "note": "хочу про неё"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["heroine_name"] == "Ада Лавлейс"
    assert data["status"] == "open"
    request_id = data["id"]
    requester_id = await _user_id(db_session, "sub-req-1")

    # свои заявки видны
    mine = (await api_client.get("/api/v1/story-requests/mine")).json()
    assert len(mine) == 1
    assert mine[0]["heroine_name"] == "Ада Лавлейс"

    # список открытых заявок обычной недоступен
    resp = await api_client.get("/api/v1/story-requests")
    assert resp.status_code == 403

    # писательница видит
    await _login(api_client, fake_google, "sub-req-2", "req2@example.com")
    await _set_role(db_session, "sub-req-2", "editor")
    listing = (await api_client.get("/api/v1/story-requests")).json()
    assert any(r["id"] == request_id for r in listing)

    # пишет официальную историю по заявке
    resp = await api_client.post(
        "/api/v1/stories/official",
        data={
            "title": "по заявке читательницы",
            "text": "длинный текст официальной истории который проходит порог в двести символов "
            "потому что иначе валидация не пропустит форму и весь сценарий заявок "
            "не сможет дойти до конца что было бы очень обидно после всей работы",
            "sources": '[{"title": "источник", "url": "https://example.com/s"}]',
            "story_request_id": request_id,
        },
    )
    assert resp.status_code == 202
    slug = resp.json()["slug"]

    # заявка закрыта и связана с историей
    await _login(api_client, fake_google, "sub-req-1", "req1@example.com")
    mine = (await api_client.get("/api/v1/story-requests/mine")).json()
    assert mine[0]["status"] == "written"
    assert mine[0]["story"]["slug"] == slug

    # публикация: авторка идеи получает уведомление
    author_id = await _user_id(db_session, "sub-req-2")
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    story_id = story.id
    # официальная история сначала у редакторки: правим текст и отправляем дальше
    await _login(api_client, fake_google, "sub-req-3", "req3@example.com")
    await _set_role(db_session, "sub-req-3", "editor")
    assert (
        await api_client.put(
            f"/api/v1/editing/{story_id}/text",
            json={
                "text": "длинный текст официальной истории который проходит порог в двести символов "
                "потому что иначе валидация не пропустит форму и весь сценарий заявок "
                "не сможет дойти до конца что было бы очень обидно после всей работы — "
                "с редакторской правкой",
                "note": "уточнила формулировку финала",
            },
        )
    ).status_code == 204
    assert (
        await api_client.post(f"/api/v1/editing/{story_id}/send")
    ).status_code == 204

    await _set_role(db_session, "sub-req-3", "moderator")
    assert (
        await api_client.post(f"/api/v1/moderation/{story_id}/publish")
    ).status_code == 204

    await _login(api_client, fake_google, "sub-req-1", "req1@example.com")
    notes = (await api_client.get("/api/v1/notifications")).json()
    idea_notes = [i for i in notes["items"] if i["kind"] == "idea_published"]
    assert len(idea_notes) == 1
    assert idea_notes[0]["payload"]["slug"] == slug

    # страница истории: обе подписи
    detail = (await api_client.get(f"/api/v1/stories/{slug}")).json()
    assert detail["author"]["id"] == str(author_id)
    assert detail["idea_author"]["id"] == str(requester_id)

    # уборка
    fresh = await db_session.get(Story, story_id)
    if fresh:
        await db_session.delete(fresh)
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == requester_id)
    )
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == author_id)
    )
    await db_session.commit()


async def test_request_validations(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-req-4", "req4@example.com")

    # пустое имя
    resp = await api_client.post("/api/v1/story-requests", json={"heroine_name": "   "})
    assert resp.status_code == 400

    # тег не из группы
    resp = await api_client.post(
        "/api/v1/story-requests",
        json={"heroine_name": "имя", "country_tag_id": 999999},
    )
    assert resp.status_code == 400


async def test_request_requires_auth(api_client):
    assert (
        await api_client.post("/api/v1/story-requests", json={"heroine_name": "имя"})
    ).status_code == 401
    assert (await api_client.get("/api/v1/story-requests/mine")).status_code == 401
    assert (await api_client.get("/api/v1/story-requests")).status_code == 401
