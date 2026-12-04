import re

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuthIdentity, User, UserProfile
from app.services import auth as auth_service

LOCAL_PROVIDER = "local"

_hasher = PasswordHasher()  # argon2id, настройки по умолчанию устойчивы к перебору

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LEN = 8
MAX_PASSWORD_LEN = 128


def _validate_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 320 or not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="некорректный адрес электронной почты")
    return email


def _validate_password(password: str) -> str:
    if not (MIN_PASSWORD_LEN <= len(password) <= MAX_PASSWORD_LEN):
        raise HTTPException(
            status_code=400,
            detail=f"пароль должен быть от {MIN_PASSWORD_LEN} до {MAX_PASSWORD_LEN} символов",
        )
    if password.strip() == "" or re.fullmatch(r"\d+", password):
        # только пробелы или только цифры — отклоняем, остальное доверяем выбору
        raise HTTPException(status_code=400, detail="слишком простой пароль")
    return password


async def register(
    db: AsyncSession, email: str, password: str, display_name: str | None
) -> User:
    # собственная регистрация: email как идентификатор, пароль хранится хэшем
    email = _validate_email(email)
    _validate_password(password)

    existing = (
        await db.execute(
            select(AuthIdentity).where(
                AuthIdentity.provider == LOCAL_PROVIDER, AuthIdentity.provider_sub == email
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="аккаунт с такой почтой уже есть")

    user = User()
    db.add(user)
    await db.flush()

    db.add(
        AuthIdentity(
            user_id=user.id,
            provider=LOCAL_PROVIDER,
            provider_sub=email,
            email=email,
            password_hash=_hasher.hash(password),
        )
    )
    name = (display_name or "").strip()
    db.add(UserProfile(user_id=user.id, display_name=name or None))
    await db.flush()
    return user


async def login(db: AsyncSession, email: str, password: str) -> User:
    email = email.strip().lower()
    identity = (
        await db.execute(
            select(AuthIdentity).where(
                AuthIdentity.provider == LOCAL_PROVIDER, AuthIdentity.provider_sub == email
            )
        )
    ).scalar_one_or_none()
    if identity is None or identity.password_hash is None:
        # одинаковый ответ для «нет аккаунта» и «неверный пароль»
        # чтобы нельзя было перебором понять, есть ли аккаунт
        raise HTTPException(status_code=401, detail="неверная почта или пароль")

    try:
        _hasher.verify(identity.password_hash, password)
    except VerifyMismatchError:
        raise HTTPException(status_code=401, detail="неверная почта или пароль") from None

    user = await db.get(User, identity.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="неверная почта или пароль")
    if user.is_banned:
        raise HTTPException(status_code=403, detail="аккаунт заблокирован")

    # при потребности argon2 сам предложит сменить хэш на свежие параметры
    if _hasher.check_needs_rehash(identity.password_hash):
        identity.password_hash = _hasher.hash(password)
        db.add(identity)

    return user


__all__ = ["LOCAL_PROVIDER", "auth_service", "login", "register"]
