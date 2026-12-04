import pytest
from argon2.exceptions import VerifyMismatchError

from app.services.password_auth import _hasher

pytestmark = pytest.mark.asyncio


async def _register(api_client, email: str, password: str = "стартовый-пароль"):
    resp = await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "accept_terms": True,
            "accept_pd": True,
            "accept_age": True,
        },
    )
    assert resp.status_code == 201


async def test_password_status_and_change(api_client):
    await _register(api_client, "change@example.com")

    # у свежего аккаунта пароль есть
    status = (await api_client.get("/api/v1/auth/password/status")).json()
    assert status["has_password"] is True
    assert status["email"] == "change@example.com"

    # смена без текущего → 400
    resp = await api_client.put(
        "/api/v1/auth/password", json={"new_password": "новый-пароль-123"}
    )
    assert resp.status_code == 400

    # смена с неверным текущим → 401
    resp = await api_client.put(
        "/api/v1/auth/password",
        json={"new_password": "новый-пароль-123", "current_password": "неверный"},
    )
    assert resp.status_code == 401

    # правильная смена
    resp = await api_client.put(
        "/api/v1/auth/password",
        json={"new_password": "новый-пароль-123", "current_password": "стартовый-пароль"},
    )
    assert resp.status_code == 204

    # по старому не входит, по новому входит
    await api_client.post("/api/v1/auth/logout")
    resp = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "change@example.com", "password": "стартовый-пароль"},
    )
    assert resp.status_code == 401
    resp = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "change@example.com", "password": "новый-пароль-123"},
    )
    assert resp.status_code == 204


async def test_set_password_for_google_account(api_client, db_session, fake_google):
    # google-аккаунт получает пароль и может входить по почте
    fake_google(sub="sub-gpass-1", email="googleacc@example.com")
    resp = await api_client.get("/api/v1/auth/google/callback")
    assert resp.status_code == 302

    status = (await api_client.get("/api/v1/auth/password/status")).json()
    assert status["has_password"] is False
    assert status["has_google"] is True
    assert status["email"] == "googleacc@example.com"

    # установка без текущего пароля — сразу
    resp = await api_client.put(
        "/api/v1/auth/password", json={"new_password": "пароль-для-гугла-1"}
    )
    assert resp.status_code == 204

    # теперь по почте с паролем тоже входит
    await api_client.post("/api/v1/auth/logout")
    resp = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "googleacc@example.com", "password": "пароль-для-гугла-1"},
    )
    assert resp.status_code == 204

    # статус обновился
    status = (await api_client.get("/api/v1/auth/password/status")).json()
    assert status["has_password"] is True


async def test_new_hash_is_argon2_and_verifies(api_client, db_session):
    from sqlalchemy import select

    from app.models import AuthIdentity

    await _register(api_client, "hashcheck@example.com")
    await api_client.put(
        "/api/v1/auth/password",
        json={"new_password": "после-смены-пароль", "current_password": "стартовый-пароль"},
    )
    identity = (
        await db_session.execute(
            select(AuthIdentity).where(
                AuthIdentity.provider == "local",
                AuthIdentity.email == "hashcheck@example.com",
            )
        )
    ).scalar_one()
    assert identity.password_hash.startswith("$argon2")
    _hasher.verify(identity.password_hash, "после-смены-пароль")
    with pytest.raises(VerifyMismatchError):
        _hasher.verify(identity.password_hash, "стартовый-пароль")


async def test_password_endpoints_require_auth(api_client):
    assert (await api_client.get("/api/v1/auth/password/status")).status_code == 401
    resp = await api_client.put(
        "/api/v1/auth/password", json={"new_password": "какой-то-пароль"}
    )
    assert resp.status_code == 401
