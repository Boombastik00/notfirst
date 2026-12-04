import pytest

pytestmark = pytest.mark.asyncio


async def test_register_login_flow(api_client):
    # основная регистрация: почта + пароль
    resp = await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "Аня@Example.com ",
            "password": "хороший-пароль-123",
            "display_name": "аня",
            "accept_terms": True,
            "accept_pd": True,
            "accept_age": True,
        },
    )
    assert resp.status_code == 201

    # сразу вошли: сессия работает
    me = (await api_client.get("/api/v1/auth/me")).json()
    assert me["email"] == "аня@example.com"
    assert me["display_name"] == "аня"
    assert me["onboarding_completed"] is False

    # logout и повторный вход
    await api_client.post("/api/v1/auth/logout")
    assert (await api_client.get("/api/v1/auth/me")).status_code == 401

    resp = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "Аня@Example.com", "password": "хороший-пароль-123"},
    )
    assert resp.status_code == 204
    me = (await api_client.get("/api/v1/auth/me")).json()
    assert me["email"] == "аня@example.com"


async def test_register_requires_consents(api_client):
    # без согласий регистрация невозможна
    resp = await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "no-consent@example.com",
            "password": "password-123",
            "accept_terms": True,
            "accept_pd": False,
            "accept_age": True,
        },
    )
    assert resp.status_code == 400


async def test_register_validations(api_client):
    # дубликат почты
    await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "dup@example.com",
            "password": "password-123",
            "accept_terms": True,
            "accept_pd": True,
            "accept_age": True,
        },
    )
    resp = await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "dup@example.com",
            "password": "password-456",
            "accept_terms": True,
            "accept_pd": True,
            "accept_age": True,
        },
    )
    assert resp.status_code == 409

    # слабые пароли и битая почта
    for email, pwd in [
        ("bad@example.com", "123"),  # короткий
        ("bad@example.com", "12345678"),  # только цифры
        ("not-an-email", "password-123"),  # почта
    ]:
        resp = await api_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": pwd,
                "accept_terms": True,
                "accept_pd": True,
                "accept_age": True,
            },
        )
        assert resp.status_code == 400, (email, pwd)


async def test_login_wrong_password_same_error(api_client):
    # одинаковый ответ для несуществующей почты и неверного пароля
    await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "brute@example.com",
            "password": "password-123",
            "accept_terms": True,
            "accept_pd": True,
            "accept_age": True,
        },
    )
    await api_client.post("/api/v1/auth/logout")

    wrong = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "brute@example.com", "password": "password-456"},
    )
    missing = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "net-takogo@example.com", "password": "password-456"},
    )
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json()["detail"] == missing.json()["detail"]


async def test_password_never_stored_in_clear(api_client, db_session):
    from sqlalchemy import select

    from app.models import AuthIdentity

    await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "hash-check@example.com",
            "password": "секретный-пароль",
            "accept_terms": True,
            "accept_pd": True,
            "accept_age": True,
        },
    )
    identity = (
        await db_session.execute(
            select(AuthIdentity).where(AuthIdentity.provider == "local")
        )
    ).scalars().all()
    ours = next(i for i in identity if i.email == "hash-check@example.com")
    assert ours.password_hash is not None
    assert ours.password_hash.startswith("$argon2")
    assert "секретный-пароль" not in ours.password_hash


async def test_onboarding_rejects_under_18(api_client, db_session):
    # 18+: категория до 18 больше не принимается
    from sqlalchemy import select

    from app.models import Tag, TagGroup

    under18 = (
        await db_session.execute(
            select(Tag.id)
            .join(TagGroup, TagGroup.id == Tag.group_id)
            .where(TagGroup.code == "age_categories", Tag.slug == "under-18")
        )
    ).scalar_one()

    await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "teen@example.com",
            "password": "password-123",
            "accept_terms": True,
            "accept_pd": True,
            "accept_age": True,
        },
    )
    resp = await api_client.post(
        "/api/v1/onboarding",
        json={"age_tag_id": under18, "skip": False},
    )
    assert resp.status_code == 400
    assert "18" in resp.json()["detail"]
