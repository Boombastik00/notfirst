import pytest
from sqlalchemy import select

from app.models import Story, StoryTag

pytestmark = pytest.mark.asyncio


async def _login(api_client, fake_google, sub, email):
    fake_google(sub=sub, email=email)
    resp = await api_client.get("/api/v1/auth/google/callback")
    assert resp.status_code == 302


async def _tag_id(db_session, group_code: str, slug: str) -> int:
    from app.models import Tag, TagGroup

    return (
        await db_session.execute(
            select(Tag.id)
            .join(TagGroup, TagGroup.id == Tag.group_id)
            .where(TagGroup.code == group_code, Tag.slug == slug)
        )
    ).scalar_one()


async def test_multi_tags_submit_and_moderation_edit(api_client, db_session, fake_google):
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-multi-1", "multi1@example.com")

    it = await _tag_id(db_session, "fields", "it")
    medicine = await _tag_id(db_session, "professions", "medicine")
    education = await _tag_id(db_session, "professions", "education")
    impostor = await _tag_id(db_session, "obstacles", "self-impostor")
    age_timing = await _tag_id(db_session, "obstacles", "age-timing")

    resp = await api_client.post(
        "/api/v1/stories/submit",
        json={
            "text": "я сменила две профессии и каждый раз чувствовала себя самозванкой "
            "но всё же дошла до места где мне хорошо и хочу поддержать тех кто в начале пути",
            "title": "два пути",
            "field_tag_ids": [it],
            "profession_tag_ids": [medicine, education],
            "obstacle_tag_ids": [impostor, age_timing],
            "consent_publication": True,
        },
    )
    assert resp.status_code == 202
    slug = resp.json()["slug"]

    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    story_id = story.id
    story_tags = set(
        (await db_session.execute(select(StoryTag.tag_id).where(StoryTag.story_id == story_id)))
        .scalars()
        .all()
    )
    assert story_tags == {it, medicine, education, impostor, age_timing}

    # модераторша видит все теги в очереди
    await _set_role(db_session, "sub-multi-1", UserRole.MODERATOR)
    pending = (await api_client.get("/api/v1/moderation/pending")).json()
    entry = next(p for p in pending if p["slug"] == slug)
    assert sorted(entry["profession_tag_ids"]) == sorted([medicine, education])
    assert sorted(entry["obstacle_tag_ids"]) == sorted([impostor, age_timing])
    assert entry["field_tag_ids"] == [it]

    # при публикации оставляет только одну профессию
    assert (
        await api_client.post(
            f"/api/v1/moderation/{entry['id']}/publish",
            json={
                "field_tag_ids": [it],
                "profession_tag_ids": [education],
                "obstacle_tag_ids": [impostor],
            },
        )
    ).status_code == 204

    db_session.expire_all()
    story_tags = set(
        (await db_session.execute(select(StoryTag.tag_id).where(StoryTag.story_id == story_id)))
        .scalars()
        .all()
    )
    assert story_tags == {it, education, impostor}

    # карточка показывает профессию
    detail = (await api_client.get(f"/api/v1/stories/{slug}")).json()
    assert detail["profession"] == "Образование"

    story = await db_session.get(Story, story_id)
    await db_session.delete(story)
    await db_session.commit()


async def test_official_story_multi_tags(api_client, db_session, fake_google):
    from app.models import StorySource
    from app.models.enums import UserRole
    from tests.test_badges import _set_role

    await _login(api_client, fake_google, "sub-multi-2", "multi2@example.com")
    await _set_role(db_session, "sub-multi-2", UserRole.EDITOR)

    medicine = await _tag_id(db_session, "professions", "medicine")
    science = await _tag_id(db_session, "professions", "science")
    russia = await _tag_id(db_session, "countries", "russia")

    resp = await api_client.post(
        "/api/v1/stories/official",
        json={
            "title": "врач и исследовательница",
            "text": "официальная история о женщине которая совмещала врачебную практику "
            "и научную работу и не отказалась ни от того ни от другого несмотря на сомнения "
            "окружающих и собственные сомнения тоже текст длинный потому что минимум двести",
            "sources": [{"title": "архив", "url": "https://example.com/a"}],
            "profession_tag_ids": [medicine, science],
            "country_tag_id": russia,
        },
    )
    assert resp.status_code == 202
    slug = resp.json()["slug"]

    story = (await db_session.execute(select(Story).where(Story.slug == slug))).scalar_one()
    story_id = story.id
    story_tags = set(
        (await db_session.execute(select(StoryTag.tag_id).where(StoryTag.story_id == story_id)))
        .scalars()
        .all()
    )
    assert story_tags == {medicine, science}
    assert story.country_tag_id == russia

    # уборка
    sources = (
        await db_session.execute(select(StorySource).where(StorySource.story_id == story_id))
    ).scalars().all()
    for s in sources:
        await db_session.delete(s)
    await db_session.delete(story)
    await db_session.commit()
