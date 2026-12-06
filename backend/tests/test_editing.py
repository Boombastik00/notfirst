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


async def _set_role(db_session, sub, role):
    from tests.test_badges import _set_role as set_role

    await set_role(db_session, sub, role)


TEXT = (
    "официальная история про сильную героиню которая шла к своей цели вопреки "
    "всем сомнениям и препятствиям и этот текст достаточно длинный чтобы пройти "
    "минимальный порог в двести символов для официальной истории"
)
TEXT2 = (
    "официальная история про сильную героиню которая шла к своей цели вопреки "
    "всем сомнениям и препятствиям и этот текст достаточно длинный чтобы пройти "
    "минимальный порог — теперь с редакторской правкой и уточнённым финалом"
)


async def test_editing_chain_and_permissions(api_client, db_session, fake_google):
    # авторка пишет официальную историю
    await _login(api_client, fake_google, "sub-ed-1", "ed1@example.com")
    await _set_role(db_session, "sub-ed-1", "editor")
    author_id = await _user_id(db_session, "sub-ed-1")
    resp = await api_client.post(
        "/api/v1/stories/official",
        data={
            "title": "редактируемая история",
            "text": TEXT,
            "sources": '[{"title": "ист", "url": "https://example.com/e"}]',
        },
    )
    assert resp.status_code == 202
    slug = resp.json()["slug"]
    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    story_id = story.id

    # история в очереди редакторки, НЕ в очереди модераторши
    editing = (await api_client.get("/api/v1/editing/pending")).json()
    assert any(e["slug"] == slug for e in editing)
    pending = (await api_client.get("/api/v1/moderation/pending")).json()
    assert all(p["slug"] != slug for p in pending)

    # публикация редактируемой недоступна модераторше
    await _login(api_client, fake_google, "sub-ed-2", "ed2@example.com")
    await _set_role(db_session, "sub-ed-2", "moderator")
    assert (
        await api_client.post(f"/api/v1/moderation/{story_id}/publish")
    ).status_code == 404

    # правка текста редакторкой (другой юзер)
    await _login(api_client, fake_google, "sub-ed-3", "ed3@example.com")
    await _set_role(db_session, "sub-ed-3", "editor")
    editor_id = await _user_id(db_session, "sub-ed-3")
    assert (
        await api_client.put(
            f"/api/v1/editing/{story_id}/text",
            json={"text": TEXT2, "note": "уточнила финал"},
        )
    ).status_code == 204

    # отправить без сейва нельзя было бы, но после сейва — можно
    assert (
        await api_client.post(f"/api/v1/editing/{story_id}/send")
    ).status_code == 204

    # теперь история у модераторши с заметкой редакторки
    await _login(api_client, fake_google, "sub-ed-2", "ed2@example.com")
    pending = (await api_client.get("/api/v1/moderation/pending")).json()
    entry = next(p for p in pending if p["slug"] == slug)
    assert entry["editor_note"] == "уточнила финал"
    assert entry["edited_by"] == str(editor_id)

    # публикация: двойная подпись
    assert (
        await api_client.post(f"/api/v1/moderation/{story_id}/publish")
    ).status_code == 204
    detail = (await api_client.get(f"/api/v1/stories/{slug}")).json()
    assert detail["author"]["id"] == str(author_id)
    assert detail["editor"]["id"] == str(editor_id)
    assert detail["editor"]["display_name"]

    # «мои истории» у редакторки с пометкой
    await _login(api_client, fake_google, "sub-ed-3", "ed3@example.com")
    mine = (await api_client.get("/api/v1/profile/stories")).json()
    edited = next(i for i in mine["items"] if i["slug"] == slug)
    assert edited["edited_by_me"] is True

    # уборка
    fresh = await db_session.get(Story, story_id)
    if fresh:
        await db_session.delete(fresh)
    from app.models import Notification

    for uid in [author_id, editor_id]:
        await db_session.execute(
            Notification.__table__.delete().where(Notification.user_id == uid)
        )
    await db_session.commit()


async def test_editing_permissions(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-ed-4", "ed4@example.com")
    await _set_role(db_session, "sub-ed-4", "editor")
    resp = await api_client.post(
        "/api/v1/stories/official",
        data={
            "title": "для прав доступа",
            "text": TEXT,
            "sources": '[{"title": "ист", "url": "https://example.com/p"}]',
        },
    )
    story_id = resp.json()["slug"]

    # обычная пользовательница не видит очередь редактуры
    await _login(api_client, fake_google, "sub-ed-5", "ed5@example.com")
    assert (await api_client.get("/api/v1/editing/pending")).status_code == 403
    resp = await api_client.put(
        f"/api/v1/editing/{story_id}/text", json={"text": TEXT2}
    )
    assert resp.status_code in (403, 404)

    # короткая правка не проходит
    await _login(api_client, fake_google, "sub-ed-4", "ed4@example.com")
    editing = (await api_client.get("/api/v1/editing/pending")).json()
    entry = next(e for e in editing if e["slug"] == story_id)
    resp = await api_client.put(
        f"/api/v1/editing/{entry['id']}/text", json={"text": "коротко"}
    )
    assert resp.status_code == 422

    # уборка
    story = (
        await db_session.execute(select(Story).where(Story.slug == story_id))
    ).scalar_one()
    await db_session.delete(story)
    await db_session.commit()
