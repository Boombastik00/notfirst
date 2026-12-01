import pytest
from sqlalchemy import select

from app.models import Comment, Story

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


async def _story_id(db_session, slug=SLUG):
    return (
        await db_session.execute(select(Story.id).where(Story.slug == slug))
    ).scalar_one()


async def _cleanup(db_session, story_id):
    # тестовая база пересоздаётся, но убираем за собой сразу
    await db_session.execute(Comment.__table__.delete().where(Comment.story_id == story_id))
    await db_session.commit()


async def test_comments_auth_required(api_client):
    # чтение открыто всем, запись — только вошедшим
    resp = await api_client.get(f"/api/v1/stories/{SLUG}/comments")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0

    resp = await api_client.post(
        f"/api/v1/stories/{SLUG}/comments", json={"text": "привет"}
    )
    assert resp.status_code == 401

    resp = await api_client.delete("/api/v1/comments/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 401


async def test_add_list_and_soft_delete_cycle(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-cmt-1", "cmt1@example.com")
    story_id = await _story_id(db_session)

    resp = await api_client.post(
        f"/api/v1/stories/{SLUG}/comments", json={"text": "твоя история очень отозвалась"}
    )
    assert resp.status_code == 201
    created = resp.json()
    assert created["text"] == "твоя история очень отозвалась"
    assert created["is_deleted"] is False
    comment_id = created["id"]

    # пустой и пробельный текст не проходит
    assert (
        await api_client.post(f"/api/v1/stories/{SLUG}/comments", json={"text": "   "})
    ).status_code == 400
    assert (
        await api_client.post(f"/api/v1/stories/{SLUG}/comments", json={"text": ""})
    ).status_code == 422

    data = (await api_client.get(f"/api/v1/stories/{SLUG}/comments")).json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == comment_id

    # удаление мягкое: текст очищается, строка остаётся
    assert (
        await api_client.delete(f"/api/v1/comments/{comment_id}")
    ).status_code == 204
    data = (await api_client.get(f"/api/v1/stories/{SLUG}/comments")).json()
    assert data["total"] == 1
    item = data["items"][0]
    assert item["is_deleted"] is True
    assert item["text"] is None

    await _cleanup(db_session, story_id)


async def test_replies_one_level_only(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-cmt-2", "cmt2@example.com")
    story_id = await _story_id(db_session)

    top = (
        await api_client.post(
            f"/api/v1/stories/{SLUG}/comments", json={"text": "первый комментарий"}
        )
    ).json()

    reply = await api_client.post(
        f"/api/v1/stories/{SLUG}/comments",
        json={"text": "ответ на первый", "parent_id": top["id"]},
    )
    assert reply.status_code == 201
    assert reply.json()["parent_id"] == top["id"]

    # ответ на ответ — один уровень только
    deep = await api_client.post(
        f"/api/v1/stories/{SLUG}/comments",
        json={"text": "ответ на ответ", "parent_id": reply.json()["id"]},
    )
    assert deep.status_code == 400

    # порядок в списке хронологический, родитель раньше ответа
    data = (await api_client.get(f"/api/v1/stories/{SLUG}/comments")).json()
    ids = [i["id"] for i in data["items"]]
    assert ids.index(top["id"]) < ids.index(reply.json()["id"])

    await _cleanup(db_session, story_id)


async def test_reply_notifies_parent_author(api_client, db_session, fake_google):
    from app.models import Notification

    await _login(api_client, fake_google, "sub-cmt-3", "cmt3@example.com")  # авторка комментария
    parent = (
        await api_client.post(
            f"/api/v1/stories/{SLUG}/comments", json={"text": "комментарий-родитель"}
        )
    ).json()

    # себе не отвечаем уведомлением
    await api_client.post(
        f"/api/v1/stories/{SLUG}/comments",
        json={"text": "ответ себе", "parent_id": parent["id"]},
    )
    data = (await api_client.get("/api/v1/notifications")).json()
    assert not any(i["kind"] == "comment_reply" for i in data["items"])

    # другая пользовательница отвечает — уведомление летит авторке родителя
    await _login(api_client, fake_google, "sub-cmt-4", "cmt4@example.com")
    await api_client.post(
        f"/api/v1/stories/{SLUG}/comments",
        json={"text": "ответ от другой", "parent_id": parent["id"]},
    )

    await _login(api_client, fake_google, "sub-cmt-3", "cmt3@example.com")
    data = (await api_client.get("/api/v1/notifications")).json()
    matches = [i for i in data["items"] if i["kind"] == "comment_reply"]
    assert len(matches) == 1
    assert matches[0]["payload"]["slug"] == SLUG

    # уборка
    story_id = await _story_id(db_session)
    parent_user = await _user_id(db_session, "sub-cmt-3")
    await _cleanup(db_session, story_id)
    await db_session.execute(
        Notification.__table__.delete().where(Notification.user_id == parent_user)
    )
    await db_session.commit()


async def test_delete_permissions(api_client, db_session, fake_google):
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-cmt-5", "cmt5@example.com")  # авторка
    own = (
        await api_client.post(
            f"/api/v1/stories/{SLUG}/comments", json={"text": "мой комментарий"}
        )
    ).json()

    # чужая без прав — 403
    await _login(api_client, fake_google, "sub-cmt-6", "cmt6@example.com")
    assert (await api_client.delete(f"/api/v1/comments/{own['id']}")).status_code == 403

    # модераторка удаляет на месте
    await _set_role(db_session, "sub-cmt-6", UserRole.MODERATOR)
    assert (await api_client.delete(f"/api/v1/comments/{own['id']}")).status_code == 204

    # несуществующий — 404
    assert (
        await api_client.delete("/api/v1/comments/00000000-0000-0000-0000-000000000000")
    ).status_code == 404

    story_id = await _story_id(db_session)
    await _cleanup(db_session, story_id)


async def test_comment_unknown_or_draft_story_404(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-cmt-7", "cmt7@example.com")

    # несуществующий слаг
    resp = await api_client.post(
        "/api/v1/stories/net-takoy/comments", json={"text": "куда я пишу"}
    )
    assert resp.status_code == 404
    assert (
        await api_client.get("/api/v1/stories/net-takoy/comments")
    ).status_code == 404

    # черновик существует, но не опубликован
    assert (
        await api_client.post(
            "/api/v1/stories/demo-nina-scientist/comments", json={"text": "рановато"}
        )
    ).status_code == 404
    assert (
        await api_client.get("/api/v1/stories/demo-nina-scientist/comments")
    ).status_code == 404


async def test_cannot_reply_to_deleted_parent(api_client, db_session, fake_google):
    await _login(api_client, fake_google, "sub-cmt-8", "cmt8@example.com")
    story_id = await _story_id(db_session)

    top = (
        await api_client.post(
            f"/api/v1/stories/{SLUG}/comments", json={"text": "родитель на удаление"}
        )
    ).json()
    assert (await api_client.delete(f"/api/v1/comments/{top['id']}")).status_code == 204

    resp = await api_client.post(
        f"/api/v1/stories/{SLUG}/comments",
        json={"text": "ответ на удалённый", "parent_id": top["id"]},
    )
    assert resp.status_code == 400

    await _cleanup(db_session, story_id)
